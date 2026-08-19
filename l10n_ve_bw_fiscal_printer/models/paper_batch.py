# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_fiscal_printer. License LGPL-3.
"""Lote de papelería fiscal preimpresa (talonario o caja de formas libres).

El correlativo lo manda el PAPEL: este modelo solo PROPONE el siguiente
número, avisa cuando el lote se agota y detecta rangos y duplicados. El
cajero confirma o corrige lo propuesto, porque la hoja que tiene delante es
la fuente legal (PA 0071 art. 11).

Los números consumidos se cuentan sobre las FACTURAS emitidas
(account.move), no sobre las órdenes del POS: es la fuente contable
definitiva, sobrevive al cierre de la sesión y una orden que aún no facturó
no gasta número.
"""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

# Umbral del aviso de agotamiento: formatos restantes a partir de los cuales
# se advierte al cajero para que tenga listo el siguiente talonario.
LOW_STOCK_THRESHOLD = 10


class L10nVePaperBatch(models.Model):
    _name = "l10n.ve.paper.batch"
    _description = "Lote de papelería fiscal (VE)"
    _order = "company_id, type, control_from"

    name = fields.Char(
        string="Referencia",
        compute="_compute_name",
        store=True,
        readonly=False,
        help="Se propone a partir del tipo y del rango de control; puede "
             "sustituirse por la referencia de la imprenta.",
    )
    type = fields.Selection(
        [("talonario", "Talonario (contingencia)"),
         ("forma_libre", "Formas libres")],
        string="Tipo",
        required=True,
        default="talonario",
        help="Talonario: facturas manuscritas con Nº de factura y Nº de "
             "control preimpresos.\n"
             "Formas libres: hojas con solo el Nº de control preimpreso; el "
             "Nº de factura lo asigna la secuencia del diario.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Compañía",
        required=True,
        default=lambda self: self.env.company,
    )
    control_from = fields.Char(
        string="Nº de control desde", required=True)
    control_to = fields.Char(
        string="Nº de control hasta",
        help="Vacío = lote sin fin declarado: no se propone agotamiento.")
    invoice_from = fields.Char(
        string="Nº de factura desde",
        help="Solo talonarios: en formas libres el Nº de factura lo asigna "
             "la secuencia del diario.")
    invoice_to = fields.Char(string="Nº de factura hasta")
    active = fields.Boolean(default=True)

    @api.depends("type", "control_from", "control_to")
    def _compute_name(self):
        for batch in self:
            label = dict(self._fields["type"].selection).get(batch.type, "")
            rango = batch.control_from or ""
            if batch.control_to:
                rango = "%s-%s" % (rango, batch.control_to)
            batch.name = ("%s %s" % (label, rango)).strip()

    @api.constrains("control_from", "control_to", "invoice_from", "invoice_to")
    def _check_ranges(self):
        for batch in self:
            for start, end, label in (
                    (batch.control_from, batch.control_to, _("control")),
                    (batch.invoice_from, batch.invoice_to, _("factura"))):
                if start and end and self._to_int(end) < self._to_int(start):
                    raise ValidationError(_(
                        "El rango de Nº de %(label)s del lote %(batch)s está "
                        "invertido: %(start)s > %(end)s.",
                        label=label, batch=batch.display_name,
                        start=start, end=end))

    # ------------------------------------------------------------------
    # Correlativos
    # ------------------------------------------------------------------

    @staticmethod
    def _to_int(value):
        """Nº preimpreso a entero. Los formatos venezolanos son numéricos con
        ceros a la izquierda ('000009'); cualquier otra cosa devuelve None y
        desactiva la aritmética, nunca rompe el cobro."""
        value = (value or "").strip()
        return int(value) if value.isdigit() else None

    @staticmethod
    def _format_like(number, sample):
        """Formatea conservando el ancho del original ('000009')."""
        width = len((sample or "").strip())
        return str(number).zfill(width) if width else str(number)

    def _used_count(self, field_name, start, end):
        """Formatos ya facturados del rango, contados sobre account.move."""
        self.ensure_one()
        first, last = self._to_int(start), self._to_int(end)
        if first is None:
            return 0
        domain = [
            ("company_id", "=", self.company_id.id),
            (field_name, "!=", False),
            (field_name, ">=", start),
        ]
        if last is not None:
            domain.append((field_name, "<=", end))
        return self.env["account.move"].search_count(domain)

    def _next_of(self, field_name, start, end):
        """(siguiente número propuesto, restantes) o (False, None)."""
        first, last = self._to_int(start), self._to_int(end)
        if first is None:
            return False, None
        nxt = first + self._used_count(field_name, start, end)
        if last is None:
            return self._format_like(nxt, start), None
        if nxt > last:
            return False, 0
        return self._format_like(nxt, start), last - nxt + 1

    def next_numbers(self):
        """Propuesta para el frontend del POS.

        Devuelve ``{invoice, control}`` con los siguientes correlativos, más
        ``warning`` si el lote está por agotarse o ``error`` si ya se agotó
        —en cuyo caso el frontend bloquea el cobro—.
        """
        self.ensure_one()
        control, control_left = self._next_of(
            "l10n_ve_control_number", self.control_from, self.control_to)
        invoice, invoice_left = (False, None)
        if self.type == "talonario":
            invoice, invoice_left = self._next_of(
                "l10n_ve_paper_number", self.invoice_from, self.invoice_to)

        res = {"invoice": invoice or "", "control": control or ""}
        agotado = [
            label for label, left in ((_("control"), control_left),
                                      (_("factura"), invoice_left))
            if left == 0
        ]
        if agotado:
            res["error"] = _(
                "El lote de papelería '%(batch)s' agotó sus números de "
                "%(kinds)s. Registre el lote nuevo antes de seguir "
                "facturando.",
                batch=self.display_name, kinds=", ".join(agotado))
            return res
        restantes = [x for x in (control_left, invoice_left) if x is not None]
        if restantes and min(restantes) <= LOW_STOCK_THRESHOLD:
            res["warning"] = _(
                "Al lote '%(batch)s' le quedan %(left)s formatos: tenga "
                "listo el siguiente.",
                batch=self.display_name, left=min(restantes))
        return res

    def check_numbers(self, invoice, control):
        """Valida lo que DIGITÓ el cajero contra el lote.

        Devuelve el mensaje del problema, o False si los números son
        aceptables. Nunca lanza: un fallo aquí no puede tumbar un cobro.
        """
        self.ensure_one()
        for value, start, end, field_name, label in (
                (control, self.control_from, self.control_to,
                 "l10n_ve_control_number", _("control")),
                (invoice, self.invoice_from, self.invoice_to,
                 "l10n_ve_paper_number", _("factura"))):
            if not value:
                continue
            number = self._to_int(value)
            first, last = self._to_int(start), self._to_int(end)
            if number is not None and first is not None and number < first:
                return _(
                    "El Nº de %(label)s %(value)s es anterior al inicio del "
                    "lote '%(batch)s' (%(start)s).",
                    label=label, value=value, batch=self.display_name,
                    start=start)
            if number is not None and last is not None and number > last:
                return _(
                    "El Nº de %(label)s %(value)s excede el final del lote "
                    "'%(batch)s' (%(end)s).",
                    label=label, value=value, batch=self.display_name,
                    end=end)
            duplicate = self.env["account.move"].search(
                [("company_id", "=", self.company_id.id),
                 (field_name, "=", value)], limit=1)
            if duplicate:
                return _(
                    "El Nº de %(label)s %(value)s ya se usó en la factura "
                    "%(move)s.",
                    label=label, value=value, move=duplicate.display_name)
        return False
