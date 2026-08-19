# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo import fields, models


class HrPayrollStructure(models.Model):
    _inherit = "hr.payroll.structure"

    # OCA declara company_id required (payroll/models/hr_payroll_structure.py:24-30)
    # con default env.company, así que las cuatro estructuras venezolanas
    # quedarían atadas a la compañía que instaló el módulo y la ir.rule del
    # propio OCA (payroll/security/hr_payroll_security.xml:53-60) las
    # escondería de cualquier otra: en una base multicompañía la segunda
    # empresa VE no podría ni leer su estructura de nómina. La regla ya
    # contempla el caso —admite company_id = False—, solo faltaba poder
    # dejarlo vacío. Nada del motor lee structure.company_id (ni get_structure_
    # with_parents ni _get_salary_rules), y hr.contract.struct_id no declara
    # check_company, así que relajarlo no rompe ninguna comprobación.
    company_id = fields.Many2one(required=False)
