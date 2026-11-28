//! Camada de topo (research do E8, R3, atualizado depois da sondagem da T004).
//!
//! O hyper deixa chegar ao roteador tudo o que o contrato precisa tratar (`%ZZ`, `//`, `.`, `..`, `;` e
//! `OPTIONS *`), e o axum não limpa nem redireciona caminhos. O que foge do contrato é o roteador
//! responder 404 sem corpo e 405 para método não suportado. Esta camada põe a correlação e o formato em
//! toda resposta, e os *fallbacks* levam ao 404 nao-encontrado do contrato, como no E1.

use std::borrow::Cow;
use std::panic::AssertUnwindSafe;
use std::sync::Arc;
use std::time::{Duration, Instant};

use axum::Router;
use axum::extract::{MatchedPath, Request, State};
use axum::http::{HeaderValue, Method, Uri};
use axum::middleware::{self, Next};
use axum::response::{IntoResponse, Response};
use futures::FutureExt;
use percent_encoding::percent_decode_str;

use crate::erros::ErroDominio;
use crate::operacao::{CABECALHO_CORRELACAO, ESTADO, Estado, Metricas, correlacao_de};

/// Recebe cada pedido terminado, para métricas e registro (US5).
pub type Observador = Arc<dyn Fn(&Method, &Estado, u16, Duration) + Send + Sync>;

/// O status registrado quando o cliente desiste antes da resposta (a convenção do nginx, como no E7).
pub const CLIENTE_DESISTIU: u16 = 499;

#[derive(Clone, Default)]
pub struct Topo {
    pub observar: Option<Observador>,
    /// Com métricas, o roteador ganha o `GET /metrics`.
    pub metricas: Option<Arc<Metricas>>,
}

/// Quando o cliente desiste, o hyper descarta o futuro do pedido inteiro, inclusive esta camada, e nenhuma
/// linha depois do `await` roda. O `Drop` roda mesmo assim: se a resposta não saiu, o pedido é observado
/// com 499, sem contar como erro do serviço.
struct Guarda {
    observar: Option<Observador>,
    metodo: Method,
    estado: Arc<Estado>,
    inicio: Instant,
    respondido: bool,
}

impl Guarda {
    fn observar(&mut self, status: u16) {
        self.respondido = true;
        if let Some(observar) = &self.observar {
            observar(&self.metodo, &self.estado, status, self.inicio.elapsed());
        }
    }
}

impl Drop for Guarda {
    fn drop(&mut self) {
        if !self.respondido {
            self.observar(CLIENTE_DESISTIU);
        }
    }
}

/// Rota inexistente e método não suportado: o mesmo 404 do contrato, inclusive para TRACE, sem eco.
pub async fn nao_encontrado(uri: Uri) -> ErroDominio {
    let caminho = percent_decode_str(uri.path()).decode_utf8_lossy();
    ErroDominio::nao_encontrado(format!("a rota {caminho} não existe"))
}

/// Anota o modelo da rota (`/v1/municipios/{codigo}`) para as métricas e o registro. Roda só nas rotas que
/// casaram (`route_layer`), onde o `MatchedPath` existe.
async fn marcar_rota(caminho: MatchedPath, req: Request, next: Next) -> Response {
    if let Ok(estado) = ESTADO.try_with(Arc::clone) {
        estado.definir_rota(caminho.as_str());
    }
    next.run(req).await
}

async fn camada(State(topo): State<Topo>, req: Request, next: Next) -> Response {
    let inicio = Instant::now();
    let correlacao = correlacao_de(
        req.headers()
            .get(CABECALHO_CORRELACAO)
            .and_then(|v| v.to_str().ok()),
    );
    let estado = Arc::new(Estado::novo(correlacao.clone()));
    let mut guarda = Guarda {
        observar: topo.observar.clone(),
        metodo: req.method().clone(),
        estado: estado.clone(),
        inicio,
        respondido: false,
    };

    // Um panic vira 500 erro-interno, sem rastro, em vez de derrubar só a conexão.
    let resposta = ESTADO
        .scope(estado.clone(), async move {
            match AssertUnwindSafe(next.run(req)).catch_unwind().await {
                Ok(resposta) => resposta,
                Err(_) => ErroDominio::interno().into_response(),
            }
        })
        .await;

    let mut resposta = resposta;
    if let Ok(valor) = HeaderValue::from_str(&correlacao) {
        resposta.headers_mut().insert(CABECALHO_CORRELACAO, valor);
    }
    guarda.observar(resposta.status().as_u16());
    resposta
}

/// Decodifica no caminho os caracteres não reservados (letras, dígitos e `-._~`), que pela RFC 3986
/// (§6.2.2.2) equivalem aos mesmos caracteres sem codificação. Os reservados, como `%2F`, ficam como estão.
///
/// O `%` que não inicia um escape válido vira `%25` na mesma passada (convergência do E8, T046). Sem isso, a
/// normalização criaria escapes novos (`R%%34A` viraria `R%4A`), que o extrator `Path` decodificaria de novo
/// (`RJ`): o caminho seria decodificado duas vezes. Como no `Ouvinte` do E7, o texto literal chega ao handler.
pub fn normalizar_caminho(caminho: &str) -> Cow<'_, str> {
    let b = caminho.as_bytes();
    let hex = |c: u8| (c as char).to_digit(16).map(|d| d as u8);
    let mut saida: Option<Vec<u8>> = None;
    let mut i = 0;
    while i < b.len() {
        let decodificado = match (
            b[i],
            b.get(i + 1).copied().and_then(hex),
            b.get(i + 2).copied().and_then(hex),
        ) {
            (b'%', Some(alto), Some(baixo)) => Some(alto * 16 + baixo),
            _ => None,
        };
        match decodificado {
            Some(c) if c.is_ascii_alphanumeric() || matches!(c, b'-' | b'.' | b'_' | b'~') => {
                saida.get_or_insert_with(|| b[..i].to_vec()).push(c);
                i += 3;
            }
            None if b[i] == b'%' => {
                saida
                    .get_or_insert_with(|| b[..i].to_vec())
                    .extend_from_slice(b"%25");
                i += 1;
            }
            _ => {
                if let Some(s) = saida.as_mut() {
                    s.push(b[i]);
                }
                i += 1;
            }
        }
    }
    match saida {
        // Só bytes ASCII foram trocados por ASCII, então o texto continua UTF-8 válido.
        Some(s) => Cow::Owned(String::from_utf8(s).unwrap_or_else(|_| caminho.to_string())),
        None => Cow::Borrowed(caminho),
    }
}

/// Reescreve a URI antes do roteamento (convergência do E8, T044).
async fn reescrever_caminho(mut req: Request) -> Request {
    let caminho = req.uri().path();
    if let Cow::Owned(novo) = normalizar_caminho(caminho) {
        let alvo = match req.uri().query() {
            Some(q) => format!("{novo}?{q}"),
            None => novo,
        };
        let mut partes = req.uri().clone().into_parts();
        if let Ok(pq) = alvo.parse() {
            partes.path_and_query = Some(pq);
            if let Ok(uri) = Uri::from_parts(partes) {
                *req.uri_mut() = uri;
            }
        }
    }
    req
}

/// Põe a camada de topo e os *fallbacks* em volta das rotas.
///
/// Um `Router::layer` roda depois de o roteador escolher a rota, então a normalização do caminho não pode
/// ficar nele. O roteador externo não tem rotas: tudo cai no `fallback_service`, que é o roteador de verdade,
/// e a camada `map_request` do externo reescreve a URI antes disso.
pub fn com_camadas(rotas: Router, topo: Topo) -> Router {
    let interno = rotas
        .route_layer(middleware::from_fn(marcar_rota))
        .fallback(nao_encontrado)
        .method_not_allowed_fallback(nao_encontrado)
        .layer(middleware::from_fn_with_state(topo, camada));
    Router::new()
        .fallback_service(interno)
        .layer(middleware::map_request(reescrever_caminho))
}

#[cfg(test)]
mod tests {
    use super::normalizar_caminho;

    #[test]
    fn decodifica_so_os_nao_reservados() {
        for (entrada, saida) in [
            ("/v1/%75fs", "/v1/ufs"),
            ("/v1/u%66s/R%4a", "/v1/ufs/RJ"),
            ("/%2d%2E%5f%7E%30", "/-._~0"),
            ("/v1%2Fufs", "/v1%2Fufs"),
            ("/a%3Bb%25c%20d", "/a%3Bb%25c%20d"),
            ("/%ZZ%7", "/%25ZZ%257"),
            ("/R%%34A", "/R%254A"),
            ("/%%35%32J", "/%2552J"),
            ("/%", "/%25"),
            ("/x%C3%A9", "/x%C3%A9"),
            ("/%2541", "/%2541"),
            ("/sem/nada", "/sem/nada"),
        ] {
            assert_eq!(normalizar_caminho(entrada), saida, "{entrada}");
        }
        assert!(matches!(
            normalizar_caminho("/sem/nada"),
            std::borrow::Cow::Borrowed(_)
        ));
    }
}
