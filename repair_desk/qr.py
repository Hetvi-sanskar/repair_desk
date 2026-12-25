from base64 import b64encode
from io import BytesIO

import pyqrcode
from frappe.utils import get_url_to_form


def get_qr_code(doctype, name):
    buffer = BytesIO()
    pyqrcode.create(get_url_to_form(doctype, name)).svg(buffer, scale=3)
    return "data:image/svg+xml;base64," + b64encode(buffer.getvalue()).decode()