select codigo_cvm, ano, campo, premissa
from {{ ref('int_valores') }}
where premissa is not null
