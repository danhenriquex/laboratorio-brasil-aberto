-- As leituras de um pedido da pergunta 6, como o E9 faz em base.py (research R9).
-- Parâmetros: %(codigo)s, %(inicio)s, %(fim)s. Cada bloco separado por ';' é uma consulta.
select codigo_cvm, cnpj, nome, nome_comercial, situacao, data_registro, data_cancelamento, setor
from empresas where codigo_cvm = %(codigo)s;
select nome, primeiro_ano, ultimo_ano from nomes_anteriores where codigo_cvm = %(codigo)s order by primeiro_ano;
select * from documentos where codigo_cvm = %(codigo)s and ano between %(inicio)s and %(fim)s order by ano;
select * from resultados where codigo_cvm = %(codigo)s and ano between %(inicio)s and %(fim)s;
select ano, campo, motivo from motivos where codigo_cvm = %(codigo)s and ano between %(inicio)s and %(fim)s;
select ano, campo, premissa from premissas_aplicadas
where codigo_cvm = %(codigo)s and ano between %(inicio)s and %(fim)s order by campo, premissa;
select ano, selic_ano, ipca_ano, fonte, coletado_em from series_anuais where ano between %(inicio)s and %(fim)s
