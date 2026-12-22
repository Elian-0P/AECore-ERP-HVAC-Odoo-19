from odoo import fields


def peek(env, code):
    """The next number of a sequence, without using it up: the wizard shows it, saving takes it."""
    seq = env["ir.sequence"].sudo().search([("code", "=", code)], limit=1)
    if not seq:
        return False
    today = fields.Date.context_today(seq)
    seq = seq.with_context(ir_sequence_date=today, ir_sequence_date_range=today)  # %(range_year)s = this year
    number = seq.number_next_actual
    if seq.use_date_range:
        year = seq.date_range_ids.filtered(lambda r: r.date_from <= today <= r.date_to)[:1]
        number = year.number_next_actual if year else 1  # a new year starts at 0001
    return seq.get_next_char(number)


def take(env, code, model, field, typed, suggested):
    """A typed number is kept. A kept suggestion takes the real next number, skipping any already typed by hand."""
    typed = (typed or "").strip()
    if typed != (suggested or "").strip():
        return typed
    while True:
        number = env["ir.sequence"].sudo().next_by_code(code)
        if not number or not env[model].sudo().search_count([(field, "=", number)]):
            return number or typed
