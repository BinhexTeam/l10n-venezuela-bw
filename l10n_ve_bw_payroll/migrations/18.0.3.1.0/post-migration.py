# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""Re-mapea las cuentas de las reglas salariales en el upgrade.

post_init_hook solo corre al INSTALAR; este script corre en el -u después de
cargar los data XML (las reglas nuevas de vacaciones/liquidación ya existen).
Regla del módulo: cada versión que cambie RULE_ACCOUNTS trae su propia
carpeta migrations/<versión>/ con este mismo patrón.

Funde las dos carpetas de la serie 19 —`19.0.2.0.0` (upgrade v1→v2) y
`19.0.3.0.0` (v3 agrega rule_ve_vac_inces_pat a RULE_ACCOUNTS)— en la versión
de destino de la serie 18. Ambas ejecutaban esta misma llamada idempotente, y
una carpeta única evita que una base con `latest_version` intermedia se salte
el remapeo: `compare()` exige `instalada < carpeta <= actual`
(`odoo/modules/migration.py:210`).
"""

from odoo import SUPERUSER_ID, api

from odoo.addons.l10n_ve_bw_payroll.hooks import post_init_hook


def migrate(cr, version):
    post_init_hook(api.Environment(cr, SUPERUSER_ID, {}))
