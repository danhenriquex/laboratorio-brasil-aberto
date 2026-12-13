package io.github.danhenriquex.brasilaberto.simulador.api;

import io.github.danhenriquex.brasilaberto.simulador.erros.EntradaInvalida;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroDominio;
import io.github.danhenriquex.brasilaberto.simulador.erros.ErroInterno;
import io.github.danhenriquex.brasilaberto.simulador.erros.NaoEncontrado;
import io.github.danhenriquex.brasilaberto.simulador.operacao.FiltroCorrelacao;
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

/** Erros em application/problem+json (RFC 9457), com o ProblemDetail do Spring, como no E4. */
@RestControllerAdvice
public class TratadorDeErros {

    public static final String ATRIBUTO_TIPO_ERRO = "erro_tipo";

    static ResponseEntity<ProblemDetail> problema(ErroDominio erro, HttpServletRequest pedido) {
        ProblemDetail corpo = ProblemDetail.forStatusAndDetail(HttpStatusCode.valueOf(erro.status()), erro.detalhe());
        corpo.setType(URI.create(erro.urn()));
        corpo.setTitle(erro.titulo());
        Object correlacao = pedido.getAttribute(FiltroCorrelacao.ATRIBUTO);
        corpo.setProperty("correlacao_id", correlacao != null ? correlacao : FiltroCorrelacao.correlacaoDe(null));
        if (erro instanceof EntradaInvalida entrada) {
            corpo.setProperty("erros", entrada.erros());
        }
        pedido.setAttribute(ATRIBUTO_TIPO_ERRO, erro.tipo());
        return ResponseEntity.status(erro.status()).contentType(MediaType.APPLICATION_PROBLEM_JSON).body(corpo);
    }

    @ExceptionHandler(ErroDominio.class)
    ResponseEntity<ProblemDetail> erroDeDominio(ErroDominio erro, HttpServletRequest pedido) {
        return problema(erro, pedido);
    }

    /** Método não suportado também é 404, como nos outros serviços do laboratório (ver "Decisões da implementação"). */
    @ExceptionHandler({NoHandlerFoundException.class, NoResourceFoundException.class, HttpRequestMethodNotSupportedException.class})
    ResponseEntity<ProblemDetail> rotaInexistente(Exception erro, HttpServletRequest pedido) {
        return problema(new NaoEncontrado("a rota " + pedido.getMethod() + " " + pedido.getRequestURI() + " não existe"), pedido);
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<ProblemDetail> tipoNaoAceito(HttpMediaTypeNotSupportedException erro, HttpServletRequest pedido) {
        return problema(new EntradaInvalida("", "o corpo precisa ser JSON (Content-Type: application/json)"), pedido);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> corpoIlegivel(HttpMessageNotReadableException erro, HttpServletRequest pedido) {
        return problema(new EntradaInvalida("", "o corpo do pedido está vazio ou não pôde ser lido"), pedido);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> erroInesperado(Exception erro, HttpServletRequest pedido) {
        return problema(new ErroInterno("erro interno do serviço"), pedido);
    }
}
