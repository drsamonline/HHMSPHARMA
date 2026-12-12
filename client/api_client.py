"""Pure HTTP LAN client for HMS + Pharmacy desktop UI (NO sqlite3 usage)."""

from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from shared.version import APP_VERSION


class ServerUnreachableError(RuntimeError):
    """Raised when the LAN server cannot be reached or fails handshake."""


def _format_error_detail(detail: Any) -> str:
    """Turn a validation-error list from the server into short readable lines."""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        return str(detail.get("msg") or detail)
    if isinstance(detail, list):
        parts = []
        for item in detail:
            if not isinstance(item, dict):
                parts.append(str(item))
                continue
            loc = [str(x) for x in (item.get("loc") or []) if str(x) != "body"]
            field = " ".join(loc).replace("_", " ").strip().title()
            msg = str(item.get("msg") or "Invalid value")
            parts.append(f"{field}: {msg}" if field else msg)
        return "\n".join(parts) if parts else "The server rejected the request."
    return str(detail)


class ApiError(RuntimeError):
    """Raised when the server returns a non-2xx API error."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class HmsPharmacyApiClient:
    """Stateless-session HTTP client communicating strictly with the LAN Server PC."""

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.token: Optional[str] = None
        self.session_data: Optional[Dict[str, Any]] = None

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, method: str, path: str, json_body: Optional[Dict[str, Any]] = None) -> Any:
        url = f"{self.base_url}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.request(method, url, json=json_body, headers=self._headers())
        except httpx.RequestError as exc:
            raise ServerUnreachableError(
                f"Cannot reach HMS+Pharmacy server at {self.base_url}: {exc}"
            ) from exc

        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise ApiError(resp.status_code, _format_error_detail(detail))
        return resp.json()

    def handshake(self) -> Dict[str, Any]:
        res = self._request("POST", "/api/v1/handshake", {"client_version": APP_VERSION})
        if not res.get("compatible"):
            raise ServerUnreachableError(
                f"Client version {APP_VERSION} is unsupported. Minimum supported: {res.get('min_supported')}"
            )
        return res

    def setup_status(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/setup/status")

    def initialize_server(
        self,
        *,
        admin_username: str,
        admin_password: str,
        hospital_name: str,
        pharmacy_name: str,
        fromdate: str,
        todate: str,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/setup/initialize",
            {
                "admin_username": admin_username,
                "admin_password": admin_password,
                "hospital_name": hospital_name,
                "pharmacy_name": pharmacy_name,
                "fromdate": fromdate,
                "todate": todate,
            },
        )

    def login(self, username: str, password: str) -> Dict[str, Any]:
        res = self._request("POST", "/api/v1/auth/login", {"username": username, "password": password})
        self.token = res["access_token"]
        self.session_data = res
        return res

    def logout(self) -> None:
        if self.token:
            try:
                self._request("POST", "/api/v1/auth/logout")
            finally:
                self.token = None
                self.session_data = None

    def list_users(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/users")

    def create_user(
        self,
        *,
        username: str,
        password: str,
        role: str,
        can_add: bool,
        can_edit: bool,
        can_delete: bool,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/users",
            {
                "username": username,
                "password": password,
                "role": role,
                "can_add": can_add,
                "can_edit": can_edit,
                "can_delete": can_delete,
            },
        )

    def update_user(self, uid: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("PUT", f"/api/v1/users/{uid}", payload)

    def list_audit(self, limit: int = 200) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/audit?limit={limit}")

    def trigger_backup(self) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/admin/backup")

    def list_backups(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/admin/backups")

    # ------------------------------------------------------------------
    # Licence: state of this installation, and activation of a key
    # ------------------------------------------------------------------
    def licence_status(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/licence/status")

    def activate_licence(self, key: str) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/licence/activate", {"key": key})

    # ------------------------------------------------------------------
    # Slice 1: Organization, Settings, Fiscal Year & Master Catalogs
    # ------------------------------------------------------------------
    def get_company_settings(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/settings/company")

    def update_company_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/settings/company", payload)

    def perform_year_end(self, *, new_company_code: str, new_fromdate: str, new_todate: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/settings/year-end",
            {
                "new_company_code": new_company_code,
                "new_fromdate": new_fromdate,
                "new_todate": new_todate,
            },
        )

    def get_system_settings(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/settings/system")

    def update_hms_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/settings/hms", payload)

    def update_pharm_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/settings/pharmacy", payload)

    def list_hms_master(self, entity: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/masters/{entity}")

    def save_hms_master(self, entity: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", f"/api/v1/hms/masters/{entity}", payload)

    def delete_hms_master(self, entity: str, key: str) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/masters/{entity}/{key}")

    def get_timemaster(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/hms/masters/timemaster")

    def update_timemaster(self, halftime: str, fulltime: str) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/hms/masters/timemaster", {"halftime": halftime, "fulltime": fulltime})

    def list_staywise_charges(self, staytype: int, inscomp: int = 0) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/masters/staywise-charges?staytype={staytype}&inscomp={inscomp}")

    def generate_staywise_charges(self, staytype: int, inscomp: int = 0) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/masters/staywise-charges/generate", {"staytype": staytype, "inscomp": inscomp})

    def save_staywise_charges(self, staytype: int, inscomp: int, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/hms/masters/staywise-charges", {"staytype": staytype, "inscomp": inscomp, "items": items})

    def list_pharm_master(self, entity: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/pharmacy/masters/{entity}")

    def save_pharm_master(self, entity: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", f"/api/v1/pharmacy/masters/{entity}", payload)

    def delete_pharm_master(self, entity: str, key: str) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/masters/{entity}/{key}")

    # ------------------------------------------------------------------
    # Slice 2: Front Desk (Appointments, OPD/IPD Reg, Investigation, Transfer, Tokens)
    # ------------------------------------------------------------------
    def get_case_counter(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/hms/case-counter")

    def update_case_counter(self, opd: int, ind: int, year: str) -> Dict[str, Any]:
        return self._request("PUT", "/api/v1/hms/case-counter", {"opd": opd, "ind": ind, "year": year})

    def alter_room_status(self, room: str, flag: int) -> Dict[str, Any]:
        return self._request("PUT", f"/api/v1/hms/room-status/{room}", {"flag": flag})

    def list_appointments(self, app_date: str = "", doctor: Optional[int] = None) -> List[Dict[str, Any]]:
        qs = []
        if app_date:
            qs.append(f"app_date={app_date}")
        if doctor is not None:
            qs.append(f"doctor={doctor}")
        suffix = ("?" + "&".join(qs)) if qs else ""
        return self._request("GET", f"/api/v1/hms/appointments{suffix}")

    def save_appointment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/appointments", payload)

    def delete_appointment(self, no: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/appointments/{no}")

    def list_opd_cases(self, search: str = "", reg_date: str = "", pending_only: bool = False) -> List[Dict[str, Any]]:
        return self._request(
            "GET",
            f"/api/v1/hms/opd-cases?search={search}&reg_date={reg_date}&pending_only={'true' if pending_only else 'false'}",
        )

    def lookup_opd_case(self, caseno2: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/opd-cases/lookup?caseno2={caseno2}")

    def save_opd_case(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/opd-cases", payload)

    def delete_opd_case(self, caseno2: str, visitno: Optional[int] = None) -> Dict[str, Any]:
        v_qs = f"&visitno={visitno}" if visitno is not None else ""
        return self._request("DELETE", f"/api/v1/hms/opd-cases?caseno2={caseno2}{v_qs}")

    def list_parameters(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/parameters")

    def save_parameter(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/parameters", payload)

    def get_primary_investigation(self, caseno2: str, visitno: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/opd-investigation?caseno2={caseno2}&visitno={visitno}")

    def save_primary_investigation(self, caseno2: str, visitno: int, parameters: List[Dict[str, Any]], reactions: List[str]) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/hms/opd-investigation",
            {"caseno2": caseno2, "visitno": visitno, "parameters": parameters, "reactions": reactions},
        )

    def list_available_rooms(self, stay_type: Optional[int] = None) -> List[Dict[str, Any]]:
        qs = f"?stay_type={stay_type}" if stay_type is not None else ""
        return self._request("GET", f"/api/v1/hms/ipd-cases/available-rooms{qs}")

    def list_ipd_cases(self, search: str = "", admitted_only: bool = False) -> List[Dict[str, Any]]:
        return self._request(
            "GET",
            f"/api/v1/hms/ipd-cases?search={search}&admitted_only={'true' if admitted_only else 'false'}",
        )

    def save_ipd_case(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/ipd-cases", payload)

    def delete_ipd_case(self, ipdno2: str) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/ipd-cases?ipdno2={ipdno2}")

    def list_room_transfers(self, ipdno2: Optional[str] = None) -> List[Dict[str, Any]]:
        qs = f"?ipdno2={ipdno2}" if ipdno2 else ""
        return self._request("GET", f"/api/v1/hms/room-transfers{qs}")

    def transfer_room(self, ipdno2: str, fromdate: str, staytype: int, roomno: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/hms/room-transfers",
            {"ipdno2": ipdno2, "fromdate": fromdate, "staytype": staytype, "roomno": roomno},
        )

    def list_tokens_queue(self, reg_date: str = "", dr_name: str = "") -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/tokens?reg_date={reg_date}&dr_name={dr_name}")

    def call_token(self, case_row_no: int) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/tokens/call", {"case_row_no": case_row_no})

    def get_token_display(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/tokens/display")

    # ------------------------------------------------------------------
    # Slice 3: Clinical OPD/IPD, OT, Discharge, Certificates, Lab & Radiology
    # ------------------------------------------------------------------
    def list_medicines(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/medicines")

    def save_medicine(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/medicines", payload)

    def get_opd_consultation(self, caseno2: str, visitno: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/prescription?caseno2={caseno2}&visitno={visitno}")

    def save_opd_consultation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/prescription", payload)

    def list_nursing_pharmacy_items(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/nursing/pharmacy-items")

    def list_observations(self, caseno: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/nursing/observations?caseno={caseno}")

    def save_observation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/nursing/observations", payload)

    def list_ipd_schedules(self, ipdno: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/nursing/schedules?ipdno={ipdno}")

    def save_ipd_schedule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/nursing/schedules", payload)

    def list_ipd_indents(self, ipdno: Optional[str] = None) -> List[Dict[str, Any]]:
        qs = f"?ipdno={ipdno}" if ipdno else ""
        return self._request("GET", f"/api/v1/hms/nursing/indents{qs}")

    def save_ipd_indent(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/nursing/indents", payload)

    def list_ipd_treatments(self, ipdno: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/ipd/treatments?ipdno={ipdno}")

    def save_ipd_treatment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/ipd/treatments", payload)

    def list_ipd_diagnoses(self, ipdno: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/ipd/diagnoses?ipdno={ipdno}")

    def save_ipd_diagnosis(self, ipdno: str, diag_date: str, diagnosis: str) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/ipd/diagnoses", {"ipdno": ipdno, "diag_date": diag_date, "diagnosis": diagnosis})

    def list_ot_schedules(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/ot/schedules")

    def save_ot_schedule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/ot/schedules", payload)

    def list_operations(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/ot/operations")

    def save_operation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/ot/operations", payload)

    def get_discharge_summary(self, ipdno: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/discharge?ipdno={ipdno}")

    def save_discharge_summary(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/discharge", payload)

    def list_certificates(self, status_filter: str = "") -> List[Dict[str, Any]]:
        qs = f"?status_filter={status_filter}" if status_filter else ""
        return self._request("GET", f"/api/v1/hms/certificates{qs}")

    def save_certificate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/certificates", payload)

    def list_lab_tests(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/lab/tests")

    def save_lab_test(self, name: str, amount: float, department: str) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/lab/tests", {"name": name, "amount": amount, "department": department})

    def list_lab_entries(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/lab/entries")

    def save_lab_entry(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/lab/entries", payload)

    def save_lab_report(self, entryno: int, department: str, panel_name: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/hms/lab/reports",
            {"entryno": entryno, "department": department, "panel_name": panel_name, "items": items},
        )

    def list_radiology_regions(self, department: str = "") -> List[Dict[str, Any]]:
        qs = f"?department={department}" if department else ""
        return self._request("GET", f"/api/v1/hms/radiology/regions{qs}")

    def save_radiology_region(self, department: str, region: str, size: str, rate: float) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/radiology/regions", {"department": department, "region": region, "size": size, "rate": rate})

    def list_radiology_entries(self, department: str = "") -> List[Dict[str, Any]]:
        qs = f"?department={department}" if department else ""
        return self._request("GET", f"/api/v1/hms/radiology/entries{qs}")

    def save_radiology_entry(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/radiology/entries", payload)

    def audit_print(self, module: str, record_id: str, summary: str = "") -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/audit-print", {"module": module, "record_id": record_id, "summary": summary})

    # ------------------------------------------------------------------
    # Slice 4: Pharmacy Batch Stock, Dispensary, GST Sales & Patient Bills
    # ------------------------------------------------------------------
    def list_pharmacy_batches(
        self,
        itemcode: Optional[int] = None,
        only_available: bool = False,
        expiring_before: str = "",
    ) -> List[Dict[str, Any]]:
        parts: List[str] = []
        if itemcode is not None:
            parts.append(f"itemcode={itemcode}")
        if only_available:
            parts.append("only_available=true")
        if expiring_before:
            parts.append(f"expiring_before={expiring_before}")
        qs = ("?" + "&".join(parts)) if parts else ""
        return self._request("GET", f"/api/v1/pharmacy/batches{qs}")

    def add_opening_stock(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/opening-stock", payload)

    def lookup_patient_dispense_order(self, patient_type: str, case_no: str, order_date: str = "") -> Dict[str, Any]:
        qs = f"patient_type={patient_type}&case_no={case_no}"
        if order_date:
            qs += f"&order_date={order_date}"
        return self._request("GET", f"/api/v1/pharmacy/dispense/lookup-patient?{qs}")

    def list_sales_invoices(self, invoice_format: str = "", patient_type: str = "", case_no: str = "") -> List[Dict[str, Any]]:
        parts: List[str] = []
        if invoice_format:
            parts.append(f"invoice_format={invoice_format}")
        if patient_type:
            parts.append(f"patient_type={patient_type}")
        if case_no:
            parts.append(f"case_no={case_no}")
        qs = ("?" + "&".join(parts)) if parts else ""
        return self._request("GET", f"/api/v1/pharmacy/sales{qs}")

    def get_sales_invoice(self, booktype: str, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/pharmacy/sales/{booktype}/{voucherno}?salesacc_code={salesacc_code}")

    def save_sales_invoice(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/sales", payload)

    def delete_sales_invoice(self, booktype: str, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/sales/{booktype}/{voucherno}?salesacc_code={salesacc_code}")

    # ------------------------------------------------------------------
    # Patient sales returns / credit notes
    # ------------------------------------------------------------------
    def list_sales_returns(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/pharmacy/sales-returns")

    def get_sales_return(self, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/pharmacy/sales-returns/{voucherno}?salesacc_code={salesacc_code}")

    def save_sales_return(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/sales-returns", payload)

    def delete_sales_return(self, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/sales-returns/{voucherno}?salesacc_code={salesacc_code}")

    def invoice_returnable_lines(self, booktype: str, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        return self._request(
            "GET", f"/api/v1/pharmacy/sales-returns/returnable/{booktype}/{voucherno}?salesacc_code={salesacc_code}"
        )

    def list_patient_pharmacy_bills(self, case_no: str, patient_type: str = "ALL") -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/patient-pharmacy-bills?case_no={case_no}&patient_type={patient_type}")

    # ------------------------------------------------------------------
    # Slice 5A: Pharmacy Purchase Orders, Purchases (GRN) & Returns
    # ------------------------------------------------------------------
    def list_purchase_orders(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/pharmacy/purchase-orders")

    def get_purchase_order(self, ono: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/pharmacy/purchase-orders/{ono}")

    def save_purchase_order(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/purchase-orders", payload)

    def delete_purchase_order(self, ono: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/purchase-orders/{ono}")

    def purchase_order_due_register(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/pharmacy/purchase-orders/due")

    def list_purchases(self, booktype: str = "", billno: str = "") -> List[Dict[str, Any]]:
        parts: List[str] = []
        if booktype:
            parts.append(f"booktype={booktype}")
        if billno:
            parts.append(f"billno={billno}")
        qs = ("?" + "&".join(parts)) if parts else ""
        return self._request("GET", f"/api/v1/pharmacy/purchases{qs}")

    def get_purchase(self, booktype: str, voucherno: int, purchacc_code: int = 0) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/pharmacy/purchases/{booktype}/{voucherno}?purchacc_code={purchacc_code}")

    def save_purchase(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/purchases", payload)

    def delete_purchase(self, booktype: str, voucherno: int, purchacc_code: int = 0) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/purchases/{booktype}/{voucherno}?purchacc_code={purchacc_code}")

    def list_purchase_returns(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/pharmacy/purchase-returns")

    def get_purchase_return(self, voucherno: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/pharmacy/purchase-returns/{voucherno}")

    def save_purchase_return(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/pharmacy/purchase-returns", payload)

    def delete_purchase_return(self, voucherno: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/pharmacy/purchase-returns/{voucherno}")

    # ------------------------------------------------------------------
    # Slice 5B: Hospital OPD/IPD Cash Memos, Deposits & Insurance
    # ------------------------------------------------------------------
    def billing_patient_context(self, patient_type: str, case_no: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/billing/patient-context?patient_type={patient_type}&case_no={case_no}")

    def list_opd_cash_memos(self, date_from: str = "", date_to: str = "", patient: str = "") -> List[Dict[str, Any]]:
        parts: List[str] = []
        if date_from:
            parts.append(f"date_from={date_from}")
        if date_to:
            parts.append(f"date_to={date_to}")
        if patient:
            parts.append(f"patient={patient}")
        qs = ("?" + "&".join(parts)) if parts else ""
        return self._request("GET", f"/api/v1/hms/billing/opd-cash-memos{qs}")

    def get_opd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/billing/opd-cash-memos/{cashmemono}")

    def save_opd_cash_memo(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/billing/opd-cash-memos", payload)

    def delete_opd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/billing/opd-cash-memos/{cashmemono}")

    def list_ipd_cash_memos(self, date_from: str = "", date_to: str = "", patient: str = "") -> List[Dict[str, Any]]:
        parts: List[str] = []
        if date_from:
            parts.append(f"date_from={date_from}")
        if date_to:
            parts.append(f"date_to={date_to}")
        if patient:
            parts.append(f"patient={patient}")
        qs = ("?" + "&".join(parts)) if parts else ""
        return self._request("GET", f"/api/v1/hms/billing/ipd-cash-memos{qs}")

    def get_ipd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/billing/ipd-cash-memos/{cashmemono}")

    def save_ipd_cash_memo(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/billing/ipd-cash-memos", payload)

    def delete_ipd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/billing/ipd-cash-memos/{cashmemono}")

    def list_deposits(self, patient_type: str, case_no: str = "") -> List[Dict[str, Any]]:
        qs = f"?case_no={case_no}" if case_no else ""
        return self._request("GET", f"/api/v1/hms/billing/deposits/{patient_type}{qs}")

    def deposit_balance(self, patient_type: str, case_no: str) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/billing/deposit-balance?patient_type={patient_type}&case_no={case_no}")

    def save_deposit(self, patient_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", f"/api/v1/hms/billing/deposits/{patient_type}", payload)

    def delete_deposit(self, patient_type: str, no: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/billing/deposits/{patient_type}/{no}")

    def list_ipd_insurance(self, ipdno: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/billing/ipd-insurance/{ipdno}")

    def save_ipd_insurance(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/billing/ipd-insurance", payload)

    def delete_ipd_insurance(self, ipdno: str, inscomp_code: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/billing/ipd-insurance/{ipdno}/{inscomp_code}")

    def list_insurance_receivables(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/billing/insurance-receivables")

    def settle_insurance(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/billing/insurance-settle", payload)

    # ------------------------------------------------------------------
    # Slice 6A: Read-Only Reports & Registers
    # ------------------------------------------------------------------
    def report_catalog(self) -> Dict[str, Any]:
        return self._request("GET", "/api/v1/reports/catalog")

    def _report_query(self, date_from: str, date_to: str, doctor: str, department: str) -> str:
        values = {
            "date_from": date_from,
            "date_to": date_to,
            "doctor": doctor,
            "department": department,
        }
        params = urlencode({k: v for k, v in values.items() if v})
        return f"?{params}" if params else ""

    def run_report(self, report: str, date_from: str = "", date_to: str = "", doctor: str = "", department: str = "") -> Dict[str, Any]:
        qs = self._report_query(date_from, date_to, doctor, department)
        return self._request("GET", f"/api/v1/reports/{report}{qs}")

    def export_report(self, report: str, date_from: str = "", date_to: str = "", doctor: str = "", department: str = "") -> bytes:
        """Download the server-rendered CSV for a report; the run is audited as EXPORT."""
        qs = self._report_query(date_from, date_to, doctor, department)
        url = f"{self.base_url}/api/v1/reports/{report}/export{qs}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(url, headers=self._headers())
        except httpx.RequestError as exc:
            raise ServerUnreachableError(
                f"Cannot reach HMS+Pharmacy server at {self.base_url}: {exc}"
            ) from exc
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise ApiError(resp.status_code, _format_error_detail(detail))
        return resp.content

    # ------------------------------------------------------------------
    # Slice 6C: Hospital Staff Payroll
    # ------------------------------------------------------------------
    def list_designations(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/payroll/designations")

    def save_designation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/payroll/designations", payload)

    def delete_designation(self, no: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/payroll/designations/{no}")

    def list_employees(self, active_only: bool = False) -> List[Dict[str, Any]]:
        qs = "?active_only=true" if active_only else ""
        return self._request("GET", f"/api/v1/hms/payroll/employees{qs}")

    def save_employee(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/payroll/employees", payload)

    def delete_employee(self, empno: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/payroll/employees/{empno}")

    def list_payroll_attendance(self, month: str) -> List[Dict[str, Any]]:
        return self._request("GET", f"/api/v1/hms/payroll/attendance?{urlencode({'month': month})}")

    def save_payroll_attendance(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/payroll/attendance", payload)

    def list_salary(self, month: str = "", department: str = "", empno: int = 0) -> List[Dict[str, Any]]:
        params = urlencode({k: v for k, v in {"month": month, "department": department, "empno": empno}.items() if v})
        qs = f"?{params}" if params else ""
        return self._request("GET", f"/api/v1/hms/payroll/salary{qs}")

    def generate_salary(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/payroll/salary/generate", payload)

    def delete_salary(self, salary_id: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/payroll/salary/{salary_id}")

    def payslip(self, salary_id: int) -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/payroll/payslip/{salary_id}")

    # ------------------------------------------------------------------
    # Slice 6D: Hospital Internal Inventory
    # ------------------------------------------------------------------
    def list_inventory_sites(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/inventory/sites")

    def save_inventory_site(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/inventory/sites", payload)

    def delete_inventory_site(self, sitecode: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/inventory/sites/{sitecode}")

    def list_inventory_items(self, active_only: bool = False) -> List[Dict[str, Any]]:
        qs = "?active_only=true" if active_only else ""
        return self._request("GET", f"/api/v1/hms/inventory/items{qs}")

    def save_inventory_item(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/inventory/items", payload)

    def delete_inventory_item(self, itemcode: int) -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/inventory/items/{itemcode}")

    def save_inventory_inward(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/inventory/inward", payload)

    def save_inventory_issue(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/inventory/issue", payload)

    def list_inventory_transactions(
        self, txn_type: str = "", date_from: str = "", date_to: str = "", sitecode: int = 0, itemcode: int = 0
    ) -> List[Dict[str, Any]]:
        params = urlencode(
            {k: v for k, v in {"txn_type": txn_type, "date_from": date_from, "date_to": date_to, "sitecode": sitecode, "itemcode": itemcode}.items() if v}
        )
        qs = f"?{params}" if params else ""
        return self._request("GET", f"/api/v1/hms/inventory/transactions{qs}")

    def inventory_stock(self, sitecode: int = 0) -> Dict[str, Any]:
        qs = f"?sitecode={int(sitecode)}" if sitecode else ""
        return self._request("GET", f"/api/v1/hms/inventory/stock{qs}")

    # ------------------------------------------------------------------
    # Slice 7: Accounting — Vouchers & Financial Books
    # ------------------------------------------------------------------
    def list_account_ledgers(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/api/v1/hms/accounts/ledgers")

    def list_vouchers(self, date_from: str = "", date_to: str = "", vtype: str = "") -> List[Dict[str, Any]]:
        params = urlencode({k: v for k, v in {"date_from": date_from, "date_to": date_to, "vtype": vtype}.items() if v})
        qs = f"?{params}" if params else ""
        return self._request("GET", f"/api/v1/hms/accounts/vouchers{qs}")

    def get_voucher(self, vno: int, vtype: str = "JOURNAL") -> Dict[str, Any]:
        return self._request("GET", f"/api/v1/hms/accounts/vouchers/{vno}?vtype={vtype}")

    def save_voucher(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/api/v1/hms/accounts/vouchers", payload)

    def delete_voucher(self, vno: int, vtype: str = "JOURNAL") -> Dict[str, Any]:
        return self._request("DELETE", f"/api/v1/hms/accounts/vouchers/{vno}?vtype={vtype}")

    def reverse_voucher(self, vno: int, vtype: str = "JOURNAL", date_str: str = "", narration: str = "") -> Dict[str, Any]:
        payload = {k: v for k, v in {"date": date_str, "narration": narration}.items() if v}
        return self._request("POST", f"/api/v1/hms/accounts/vouchers/{vno}/reverse?vtype={vtype}", payload)

    def ledger_balances(self, date_from: str = "", date_to: str = "") -> List[Dict[str, Any]]:
        params = urlencode({k: v for k, v in {"date_from": date_from, "date_to": date_to}.items() if v})
        qs = f"?{params}" if params else ""
        return self._request("GET", f"/api/v1/hms/accounts/ledger-balances{qs}")

    def ledger_statement(self, acc_code: int, date_from: str = "", date_to: str = "") -> Dict[str, Any]:
        params = urlencode({k: v for k, v in {"date_from": date_from, "date_to": date_to}.items() if v})
        qs = f"?{params}" if params else ""
        return self._request("GET", f"/api/v1/hms/accounts/ledger-statement/{int(acc_code)}{qs}")
