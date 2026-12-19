# obs-norm-pg

Decisiones de normalización del observatorio **observa-iberoamerica** sobre datos de [OpenAlex](https://openalex.org) (CC0).

Aquí se publica, para que cualquiera pueda consultarlo, qué se ha corregido sobre los datos de OpenAlex y por qué:

- instituciones (iguales, distintas, madre e hija, país);
- autores que no son personas;
- cadenas de afiliación asignadas a instituciones.

Cada modelo del observatorio se construye a partir de un commit concreto de este repositorio, y ese commit queda registrado en el propio modelo.

## Formato

`decisiones/` es un registro de eventos que solo crece: una línea JSON por decisión o anulación, en un fichero por tipo, ordenadas por `decided_at` y `uid`. `esquema.json` da la versión del formato y la lista de ficheros. La versión 2 añade `affiliation_verdict.jsonl`; la 1 no lo tiene y se sigue leyendo.

| Fichero | Qué dice |
|---|---|
| `institution_country.jsonl` | La institución es de ese país (`country_code`) |
| `institution_same.jsonl` | `institution_id` es la misma que `same_as_id`, que es la que queda |
| `institution_distinct.jsonl` | Las dos instituciones son distintas |
| `institution_discard.jsonl` | No es una institución |
| `institution_parent.jsonl` | Su institución madre (`parent_id`; nulo, sin madre) |
| `author_person.jsonl` | El autor es una persona (`is_person` 1) o no (0) |
| `affiliation_verdict.jsonl` | Revisión por muestreo de la regla de cadenas de afiliación (ADR 0020 del observatorio): la institución que la regla propone (`institution_id`) para la autoría (`work_id`, `author_order`) está bien (`right`), mal (`wrong`) o no se sabe (`unknown`). `reason` y `evidence` pueden ir vacíos |
| `revocations.jsonl` | Anula la decisión de `revokes` (`type` y `uid`) |

Campos comunes: `uid` (UUIDv7, crece con el momento en que se tomó la decisión), `decided_by` (sha256 de quien decide, nunca un nombre), `decided_at` (UTC), `reason`, `evidence` y `assisted_by` (la IA que ayudó, si alguna). Los identificadores son los cortos de OpenAlex (`I…`, `A…`) y los ROR van sin prefijo.

Vale la decisión más reciente no anulada sobre cada institución (en «distintas», sobre cada pareja; en autores, sobre cada autor; en la revisión por muestreo, sobre cada autoría e institución propuesta); si coinciden en el segundo, la de `uid` mayor.

`python3 scripts/validar.py` comprueba el formato, el orden, las anulaciones y que el estado vigente no tenga ciclos ni instituciones distintas y la misma a la vez. Lo ejecuta el CI en cada pull request.

## Cómo colaborar

Solo por **issue**: ver [CONTRIBUTING.md](CONTRIBUTING.md).

## Licencia

Dominio público, [CC0 1.0](LICENSE), como los datos de OpenAlex.

Todavía no hay decisiones publicadas.
