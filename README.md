# obs-norm-pg

Decisiones de normalización para **observa-iberoamerica** sobre datos de [OpenAlex](https://openalex.org) (CC0).

Aquí se publica, para que cualquiera pueda consultarlo, qué se ha corregido sobre los datos de OpenAlex y por qué:

- instituciones (iguales, distintas, madre e hija, país);
- autores que no son personas, perfiles de una misma persona y trabajos que no son de un perfil;
- cadenas de afiliación asignadas a instituciones.

Cada modelo del observatorio se construye a partir de un commit concreto de este repositorio, y ese commit queda registrado en el propio modelo.

## Formato

`decisiones/` es un registro de eventos que solo crece: una línea JSON por decisión o anulación, en un fichero por tipo, ordenadas por `decided_at` y `uid`. `esquema.json` da la versión del formato y la lista de ficheros. La versión 2 añade `affiliation_verdict.jsonl`; la 3, `author_same.jsonl` y `author_different.jsonl`; la 4, `affiliation_text.jsonl`; y la 5, `author_not_work.jsonl`; las versiones anteriores no los tienen y se siguen leyendo.

| Fichero | Qué dice |
|---|---|
| `institution_country.jsonl` | La institución es de ese país (`country_code`) |
| `institution_same.jsonl` | `institution_id` es la misma que `same_as_id`, que es la que queda |
| `institution_distinct.jsonl` | Las dos instituciones son distintas |
| `institution_discard.jsonl` | No es una institución |
| `institution_parent.jsonl` | Su institución madre (`parent_id`; nulo, sin madre) |
| `author_person.jsonl` | El autor es una persona (`is_person` 1) o no (0) |
| `affiliation_verdict.jsonl` | Revisión por muestreo de la regla de cadenas de afiliación (ADR 0020 del observatorio): la institución que la regla propone (`institution_id`) para la autoría (`work_id`, `author_order`) está bien (`right`), mal (`wrong`) o no se sabe (`unknown`). `reason` y `evidence` pueden ir vacíos |
| `author_same.jsonl` | Dos perfiles de autor de OpenAlex (`author_id` y `same_as_id`, en ese orden: el primero es el menor) son la misma persona y se cuentan como una (ADR 0025 del observatorio). Exige `reason` y `evidence`. Los grupos salen de unir todas las vigentes |
| `author_different.jsonl` | Dos perfiles de autor (`author_id` y `different_from_id`, el primero el menor) son personas distintas: la propuesta de unirlos no vuelve a salir. `reason` y `evidence` pueden ir vacíos |
| `affiliation_text.jsonl` | Un trozo de la dirección (`text`, entre comas, en minúsculas y sin tildes) es de una institución (`institution_id`), no es de otra (`not_institution_id`), o las dos cosas. Con `context`, solo cuando la dirección lleva también ese otro trozo (ADR 0026 del observatorio). Exige `reason` y `evidence` |
| `author_not_work.jsonl` | El trabajo (`work_id`) no es de la persona del perfil de autor (`author_id`) en que lo puso OpenAlex: esa autoría se queda sin autor (ADR 0028 del observatorio). `signature` es la firma tal como la da OpenAlex, o nula si no viene. No dice de quién es el trabajo. Exige `reason` y `evidence` |
| `revocations.jsonl` | Anula la decisión de `revokes` (`type` y `uid`) |

Campos comunes: `uid` (UUIDv7, crece con el momento en que se tomó la decisión), `decided_by` (sha256 de quien decide, nunca un nombre), `decided_at` (UTC), `reason`, `evidence` y `assisted_by` (la IA que ayudó, si alguna). Los identificadores son los cortos de OpenAlex (`I…`, `A…`, `W…`) y los ROR van sin prefijo.

Vale la decisión más reciente no anulada sobre cada institución (en «distintas», sobre cada pareja; en autores, sobre cada autor; en los trabajos separados, sobre cada perfil, trabajo y firma; en la revisión por muestreo, sobre cada autoría e institución propuesta; en los textos de afiliación, sobre cada texto con su contexto, donde las instituciones que se retiran se acumulan); si coinciden en el segundo, la de `uid` mayor.

`python3 scripts/validar.py` comprueba el formato, el orden, las anulaciones y que el estado vigente no tenga ciclos, ni instituciones distintas y la misma a la vez, ni dos perfiles de autor separados que acaben en el mismo grupo de uniones. Lo ejecuta el CI en cada pull request.

## Juicios de modelos

`juicios/` guarda respuestas de modelos de lenguaje. **No son decisiones de una persona** y por eso no están en `decisiones/`.

`affiliation_double_yes.csv` lista las direcciones en las que dos modelos coinciden en que la institución propuesta por la regla de cadenas es correcta (ADR 0026 del observatorio). Las propuestas sin ese doble «sí» no se aplican. Se han quitado las de la colaboración LIGO, porque la persona que revisó la muestra las dio por malas.

| Columna | Qué es |
|---|---|
| `address_sha256` | Huella (sha256) de la dirección tal como la da OpenAlex en `raw_affiliation_strings`, en minúsculas, con espacios simples y sin espacios en los extremos. La dirección no se publica porque algunas llevan el nombre del autor; con los datos de OpenAlex se puede volver a calcular |
| `institution_id` | La institución de OpenAlex |

`esquema.json` dice con qué modelos y con qué snapshot de OpenAlex (`release`) se obtuvo, si la lista está completa (`complete`) y el resultado de la muestra que revisó una persona (`sample`). `instrucciones.txt` es el texto exacto que recibieron los modelos. Si cambian los modelos o las instrucciones, hace falta otra muestra.

`python3 scripts/validar_juicios.py` comprueba el formato.

## Cómo colaborar

Solo por **issue**: ver [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

Dominio público, [CC0 1.0](LICENSE), como los datos de OpenAlex.

Todavía no hay decisiones publicadas.
