# Deuda técnica tras la migración a Odoo 18.0 CE

Lo que quedó abierto al portar la suite `l10n_ve_bw_*` de la serie 19 a
**Odoo 18.0 Community** (SPEC 01). Cada punto dice qué pasa si no se atiende y
qué haría falta para cerrarlo.

## 1. Repos OCA usados y no declarados en `repos.yaml`

El proyecto Doodba expone en `odoo/custom/src/addons.yaml` seis repos que
`odoo/custom/src/repos.yaml` no declara: `sale-workflow`, `sign`,
`product-attribute`, `purchase-workflow`, `stock-logistics-warehouse` y
`stock-logistics-workflow`.

`addons.yaml` **no clona nada**: solo enlaza lo que ya está en disco. Si un
entorno nuevo corre `invoke git-aggregate`, esos repos no aparecen y el enlazado
falla o deja addons fuera del `addons_path`. Cerrarlo = añadir su entrada de
`repos.yaml` con remote y `target`.

## 2. Contradicción de licencia en las dependencias OCA de nómina

`base_time_parameter` (OCA/server-tools) y `payroll_rule_time_parameter`
(OCA/payroll) declaran `LGPL-3` en el manifest, pero sus `.py` llevan cabecera
**AGPL-3**. La suite se apoya en ambos desde `l10n_ve_bw_payroll`, que es
LGPL-3. No es un problema de uso —enlazar y heredar es legítimo—, pero conviene
reportarlo aguas arriba antes de que alguien lo lea al revés.

## 3. La `ir.rule` de `base_time_parameter` vuelve si se reinstala

El dominio original del módulo OCA es `[('company_id','in',company_ids)]`, sin
la rama `('company_id','=',False)` que el core sí escribe: **oculta los
parámetros legales sin compañía**, que son justamente los de la nómina
venezolana. `l10n_ve_bw_payroll/security/payroll_security.xml` reescribe esa
regla.

Riesgo: una reinstalación o una actualización de `base_time_parameter`
posterior a la del módulo VE restaura su `domain_force` y los parámetros
vuelven a quedar invisibles —sin error, con cálculos en cero—. Cerrarlo = PR
aguas arriba a OCA/server-tools.

## 4. `_account()` sin uso en el test del chart

`l10n_ve_bw_chart/tests/test_chart_load.py:39` conserva un helper que ya no
llama nadie tras la migración. O se usa o se borra.

## 5. Versionado por fecha del AR-I

El porcentaje del AR-I se pisa al escribirlo en `hr.contract`: se pierde el
historial por fecha que sí tienen los demás valores legales
(`base.time.parameter`, `l10n.ve.ut`). Recalcular una nómina de un período
cerrado puede dar un número distinto al que se declaró. Cerrarlo = modelo
propio fechado para el AR-I, con migración de los valores vigentes.

## 6. Avisos de RST en el arranque

La instalación imprime `<string>:38: (ERROR/3) Unexpected indentation.` al
renderizar la descripción de un addon. No procede de ninguno de los once
módulos de esta suite (sus descripciones no llegan a esa línea): sale de una
dependencia OCA. Localizarlo y reportarlo aguas arriba.

## 7. La nómina exige compañía en USD, el chart la deja en VES

`l10n_ve_bw_payroll` aborta con `UserError` si la moneda de la compañía no es
USD (`hr_payslip.py:_ve_require_usd`): los parámetros indexados —cesta ticket,
piso IMI del CEPP— están fijados en USD y convertirlos exigiría triangular
USD→VES→moneda funcional con su propio guard de tasa.

Desde la 18.0.1.1.1, `l10n_ve_bw_chart` deja la compañía venezolana en **VES**
(antes quedaba en VEF, moneda retirada en 2018, y ahí no funcionaba ninguno de
los dos). Con VES el POS fiscal y los libros van bien, pero para usar la nómina
hay que cambiar la moneda de la compañía a USD **antes** de contabilizar nada
—Odoo no deja cambiarla con asientos ya registrados—.

Cerrarlo = convertir los parámetros indexados con la tasa BCV del recibo y
retirar `_ve_require_usd`, de modo que la suite entera funcione con la compañía
en bolívares.

## 8. Tests atados a la compañía del entorno — RESUELTO (18.0.1.3.3)

`l10n_ve_bw_fiscal_printer/tests/test_fiscal_printer.py` toma
`cls.company = cls.env.company` y crea ahí su caja. Ojo con qué compañía es
esa: en un `TransactionCase` el entorno corre como **uid 1 (`__system__`)**, no
como `admin`, así que lo que manda es la compañía por defecto de uid 1. Poblar
la base por la interfaz con `admin` no rompe nada; lo que rompe es haber usado
`odoo shell` (que corre como uid 1) para asignarle la compañía venezolana.

Reproducido el 2026-08-19 apuntando uid 1 a una compañía VE en bolívares con
una caja con bridge:

- `test_action_returns_client_action` — `ERROR ... UserError: Hay varias cajas
  con bridge fiscal (Caja Bridge Entorno, Caja Test Fiscal)`: la caja del test
  convive con la de la compañía y salta el guard.
- `test_ves_rate_missing_is_zero` — `AssertionError: 1.0 != 0.0`: con la
  contabilidad en bolívares, `l10n_ve_get_ves_rate()` se salta el guard
  `ves != company.currency_id` (`pos_config.py:107`) y `_convert` devuelve
  1.0 (Bs/Bs) en vez del 0.0 que el test espera.
- Y una tercera atadura del mismo `setUpClass`: si la compañía de uid 1 **no
  tiene almacén**, ni siquiera arranca —`RedirectWarning: Please create a
  warehouse for company …` al crear la `pos.config`—, y caen los 27 tests de
  golpe.

**Cerrado el 2026-08-19** (`l10n_ve_bw_fiscal_printer` 18.0.1.3.3):
`TestFiscalPrinter` pasa de `TransactionCase` a `AccountTestInvoicingCommon` y
monta su propia compañía (`cls.company_data["company"]`), que en modo test ya
viene con almacén (`stock/models/res_company.py:196-198`). Reproducido el
escenario hostil —uid 1 en la compañía VE en bolívares con su caja con
bridge— los 27 tests pasan. La suite completa sigue en 165/165.

## 9. Avisos de `oca-checks-odoo-module` sin resolver

El linter del proyecto padre deja tres avisos que vienen de antes de la
migración y que no se tocaron para no cambiar comportamiento:

- `l10n_ve_bw_invoice_format/report/report_invoice_ve.xml:17` —
  `xml-dangerous-qweb-replace-low-priority`: el `position="replace"` de la
  fecha va en una vista de prioridad 0. Sustituye un nodo hoja, no un bloque,
  pero conviene subir la prioridad a 99 o pasar a `position="attributes"`.
- `l10n_ve_bw_payroll/data/hr_payroll_structure_data.xml:18,25,32,39` —
  `xml-duplicate-record-id`: las cuatro estructuras se declaran en dos bloques
  `<data>` distintos del mismo fichero.
- `l10n_ve_bw_payroll/data/ir_cron_data.xml:4` y
  `l10n_ve_bw_wh_iva/data/ir_sequence_data.xml:4` — `xml-deprecated-data-node`.

Además: el repo **no trae `.pre-commit-config.yaml` propio**, así que hereda el
del proyecto padre. La primera pasada del linter reformateó 20 XML (prettier);
si el repo se publica por separado conviene fijar su propia configuración.
