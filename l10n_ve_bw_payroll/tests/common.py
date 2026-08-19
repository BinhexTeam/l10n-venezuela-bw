# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo import Command

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

from ..hooks import map_rule_accounts


class PayslipVeCommon(AccountTestInvoicingCommon):
    """Compañía VE de prueba: chart genérico + cuentas ve_bw por código,
    tasa 100 Bs/USD, empleado mensual de 500 USD con ingreso 2026-01-15."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id += cls.env.ref("payroll.group_payroll_manager")
        cls.company = cls.company_data["company"]
        cls.company.country_id = cls.env.ref("base.ve")
        cls.company.l10n_ve_ivss_risk = "min"
        cls.company.l10n_ve_utilidades_days = 30

        cls.ves = cls.env.ref("base.VES")
        cls.ves.active = True
        # 1 unidad de moneda de compañía = 100 Bs
        cls.env["res.currency.rate"].create(
            {
                "currency_id": cls.ves.id,
                "name": "2026-01-01",
                "rate": 100.0,
                "company_id": cls.company.id,
            }
        )

        # Cuentas del chart ve_bw usadas por reglas y provisiones
        Account = cls.env["account.account"].with_company(cls.company)
        for code, name, atype in [
            ("610101", "Sueldos y Salarios", "expense"),
            ("610102", "Bono Nocturno", "expense"),
            ("610103", "Horas Extras", "expense"),
            ("610104", "Feriados Trabajados", "expense"),
            ("610105", "Bonificaciones", "expense"),
            ("610201", "Cesta Ticket", "expense"),
            ("610301", "Aporte IVSS", "expense"),
            ("610302", "Aporte FAOV", "expense"),
            ("610303", "Aporte RPE", "expense"),
            ("610304", "Aporte INCES", "expense"),
            ("610305", "Aporte CEPP", "expense"),
            ("610401", "Gasto Prestaciones", "expense"),
            ("610402", "Gasto Intereses Prestaciones", "expense"),
            ("610403", "Gasto Utilidades", "expense"),
            ("610404", "Gasto Vacaciones", "expense"),
            ("610405", "Gasto Bono Vacacional", "expense"),
            ("210501", "Sueldos por Pagar", "liability_current"),
            ("210502", "Cesta Ticket por Pagar", "liability_current"),
            ("210503", "IVSS por Pagar", "liability_current"),
            ("210504", "FAOV por Pagar", "liability_current"),
            ("210505", "RPE por Pagar", "liability_current"),
            ("210506", "INCES por Pagar", "liability_current"),
            ("210507", "ISLR Empleados por Pagar", "liability_current"),
            ("210508", "Liquidaciones por Pagar", "liability_current"),
            ("210510", "CEPP por Pagar", "liability_current"),
            ("210601", "Provisión Utilidades", "liability_current"),
            ("210602", "Provisión Vacaciones", "liability_current"),
            ("210603", "Provisión Bono Vacacional", "liability_current"),
            ("220101", "Provisión Prestaciones", "liability_non_current"),
            ("220102", "Provisión Intereses Prestaciones", "liability_non_current"),
            ("210704", "Otras CxP", "liability_current"),
            ("430105", "Redondeo Nómina", "income_other"),
        ]:
            Account.create(
                {
                    "code": code,
                    "name": name,
                    "account_type": atype,
                    "company_ids": [(6, 0, [cls.company.id])],
                }
            )
        map_rule_accounts(cls.env, cls.company)

        # Diario de nómina con cuenta por defecto (ajustes de redondeo)
        rounding = (
            cls.env["account.account"]
            .with_company(cls.company)
            .search(
                [("code", "=", "430105"), ("company_ids", "in", cls.company.id)],
                limit=1,
            )
        )
        cls.payroll_journal = cls.env["account.journal"].create(
            {
                "name": "Nómina VE",
                "code": "NOMI",
                "type": "general",
                "company_id": cls.company.id,
                "default_account_id": rounding.id,
            }
        )
        # La provisión asienta con el diario de la COMPAÑÍA: en OCA el diario
        # del recibo cuelga del contrato y la corrida de provisiones no tiene
        # ninguno (es un devengo de toda la empresa).
        cls.company.l10n_ve_payroll_journal_id = cls.payroll_journal
        cls.struct_regular = cls.env.ref("l10n_ve_bw_payroll.structure_ve_regular")
        cls.struct_util = cls.env.ref("l10n_ve_bw_payroll.structure_ve_utilidades")
        cls.struct_vac = cls.env.ref("l10n_ve_bw_payroll.structure_ve_vacaciones")
        cls.struct_liq = cls.env.ref("l10n_ve_bw_payroll.structure_ve_liquidacion")

        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Trabajador de Prueba",
                "company_id": cls.company.id,
            }
        )
        # El contrato se crea EXPLÍCITAMENTE y en estado 'open': hr.employee
        # no lo genera solo —eso era hr.version de Odoo 19— y contract_id solo
        # se rellena desde _assign_open_contract(), que corre al crear o
        # escribir con state='open' (hr_contract/models/hr_contract.py:342 y
        # :306-307). Sin esto el recordset sale vacío y todo el cálculo lee 0.
        #
        # El diario de nómina cuelga del CONTRATO, no de la estructura:
        # payroll_account lo define en hr.contract y hr.payslip.journal_id es
        # un related de contract_id.journal_id
        # (payroll_account/models/hr_contract.py:14 y hr_payslip.py:14).
        cls.contract = cls.env["hr.contract"].create(
            {
                "name": "Contrato de Prueba",
                "employee_id": cls.employee.id,
                "company_id": cls.company.id,
                "resource_calendar_id": cls.company.resource_calendar_id.id,
                "struct_id": cls.struct_regular.id,
                "journal_id": cls.payroll_journal.id,
                "state": "open",
                "wage": 500.0,
                "date_start": "2026-01-15",
                "schedule_pay": "monthly",
                "l10n_ve_ari_percentage": 10.0,
            }
        )

    def _make_payslip(
        self,
        struct=None,
        date_from="2026-07-01",
        date_to="2026-07-31",
        inputs=None,
        employee=None,
    ):
        emp = employee or self.employee
        slip = self.env["hr.payslip"].create(
            {
                "name": "Test",
                "employee_id": emp.id,
                "company_id": self.company.id,
                "contract_id": emp.contract_id.id,
                "struct_id": (struct or self.struct_regular).id,
                "date_from": date_from,
                "date_to": date_to,
            }
        )
        if inputs:
            # hr.payslip.input de OCA no tiene input_type_id: lleva el `code`
            # suelto, `name` y el contrato, los tres obligatorios
            # (payroll/models/hr_payslip_input.py).
            rule_inputs = {
                r.code.lower(): r for r in self.env["hr.rule.input"].search([])
            }
            slip.write(
                {
                    "input_line_ids": [
                        Command.create(
                            {
                                "code": rule_inputs[xmlid].code,
                                "name": rule_inputs[xmlid].name,
                                "contract_id": emp.contract_id.id,
                                "amount": amount,
                            }
                        )
                        for xmlid, amount in inputs.items()
                    ]
                }
            )
        slip.compute_sheet()
        return slip

    def _line(self, slip, code):
        return sum(slip.line_ids.filtered(lambda l: l.code == code).mapped("total"))
