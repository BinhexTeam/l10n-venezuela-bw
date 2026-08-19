# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo import fields, models


class HrContract(models.Model):
    _inherit = "hr.contract"

    # La nómina venezolana es quincenal por norma general, y la selection de
    # OCA payroll no trae ese valor: ofrece monthly, quarterly, semi-annually,
    # annually, weekly, bi-weekly y bi-monthly
    # (payroll/models/hr_contract.py:17-27). "bi-monthly" NO sirve de
    # equivalente —en Odoo designa el pago cada dos meses, no dos veces al
    # mes—, así que se añade el valor que el cálculo ya espera.
    # _ve_period_ratio() lo traduce a ratio 0.5 y falla duro ante cualquier
    # otra frecuencia.
    schedule_pay = fields.Selection(
        selection_add=[("semi-monthly", "Semi-monthly")],
        ondelete={"semi-monthly": "set default"},
    )

    # Sin versionado por fecha: hr.contract pisa el valor anterior al cambiar
    # el % del AR-I en marzo/junio/septiembre/diciembre. El cálculo sigue
    # siendo correcto porque lee el valor vigente; lo que se pierde frente a
    # hr.version es la trazabilidad histórica. OCA/hr 18.0 no aporta nada
    # equivalente. Recuperarla es otra spec.
    l10n_ve_ari_percentage = fields.Float(
        string="% Retención ISLR (AR-I)",
        digits=(5, 2),
        tracking=True,
        groups="payroll.group_payroll_user",
        help="Porcentaje de retención autodeterminado por el trabajador en su "
        "AR-I vigente (Decreto 1.808). En 0, no se retiene ISLR.",
    )
    l10n_ve_ivss_contributor = fields.Boolean(
        string="Cotiza IVSS/RPE",
        default=True,
        tracking=True,
        groups="payroll.group_payroll_user",
        help="Desmarcar solo para trabajadores no sujetos a cotización "
        "(p. ej. pensionados del IVSS reincorporados).",
    )
    l10n_ve_cesta_ticket = fields.Boolean(
        string="Recibe cesta ticket",
        default=True,
        tracking=True,
        groups="payroll.group_payroll_user",
        help="Beneficio de alimentación (cesta ticket socialista) indexado "
        "en USD a la tasa BCV de la fecha de pago.",
    )
