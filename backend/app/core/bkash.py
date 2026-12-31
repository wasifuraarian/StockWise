"""bKash payment gateway (sandbox) - Feature 18, owned by Mehedi Hasan Somoy.

MVC role: infrastructure. The invoice controller talks to a `gateway` with two
calls, exactly like bKash's tokenized checkout:

    create_payment()   -> a payment id (and, live, the bKash page to open)
    execute_payment()  -> COMPLETED / FAILED / WAITING

Two gateways are provided:

* SimulatedBkash (default): a built-in sandbox. It needs no internet or merchant
  account. A valid 01XXXXXXXXX wallet and the sandbox PIN 12121 complete a payment.
* LiveBkash: calls bKash's real sandbox API. It is used automatically when
  BKASH_BASE_URL, BKASH_APP_KEY, BKASH_APP_SECRET, BKASH_USERNAME and BKASH_PASSWORD
  are all set in backend/.env.
"""

import json
import re
import secrets
import urllib.error
import urllib.request
from dataclasses import dataclass
from decimal import Decimal

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR
from app.core.exceptions import DomainError, ValidationError

SANDBOX_PIN = "12121"
WALLET_PATTERN = re.compile(r"^01[3-9]\d{8}$")
COMPLETED, FAILED, WAITING = "COMPLETED", "FAILED", "WAITING"


class GatewayError(DomainError):
    """bKash could not be reached or refused the request."""

    status_code = 502


@dataclass
class Checkout:
    payment_id: str
    checkout_url: str | None = None  # the bKash page to open (live sandbox only)


@dataclass
class Outcome:
    status: str  # COMPLETED | FAILED | WAITING (not finished yet; try again)
    trx_id: str | None = None
    message: str = ""


class BkashSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    bkash_base_url: str = ""
    bkash_app_key: str = ""
    bkash_app_secret: str = ""
    bkash_username: str = ""
    bkash_password: str = ""
    bkash_callback_url: str = "http://127.0.0.1:8001/"

    @property
    def live(self) -> bool:
        return all(
            value.strip()
            for value in (
                self.bkash_base_url,
                self.bkash_app_key,
                self.bkash_app_secret,
                self.bkash_username,
                self.bkash_password,
            )
        )


def valid_wallet(number: str) -> bool:
    return bool(WALLET_PATTERN.match(number or ""))


class SimulatedBkash:
    """A local stand-in for the bKash sandbox."""

    mode = "simulated"

    def create_payment(self, *, amount: Decimal, reference: str, wallet: str) -> Checkout:
        return Checkout(payment_id="SBX" + secrets.token_hex(6).upper())

    def execute_payment(self, payment_id: str, *, pin: str | None) -> Outcome:
        if (pin or "").strip() != SANDBOX_PIN:
            return Outcome(WAITING, message=f"Incorrect bKash PIN. In the sandbox use {SANDBOX_PIN}.")
        return Outcome(COMPLETED, trx_id="SBX" + secrets.token_hex(5).upper(), message="Payment completed")


class LiveBkash:
    """bKash tokenized checkout, sandbox environment."""

    mode = "sandbox"

    def __init__(self, settings: BkashSettings, timeout: int = 20) -> None:
        self.settings = settings
        self.timeout = timeout
        self.base = settings.bkash_base_url.rstrip("/")

    def create_payment(self, *, amount: Decimal, reference: str, wallet: str) -> Checkout:
        data = self._post(
            "/tokenized/checkout/create",
            {
                "mode": "0011",
                "payerReference": wallet,
                "callbackURL": self.settings.bkash_callback_url,
                "amount": f"{amount:.2f}",
                "currency": "BDT",
                "intent": "sale",
                "merchantInvoiceNumber": reference,
            },
            token=self._grant_token(),
        )
        if not data.get("paymentID") or not data.get("bkashURL"):
            raise GatewayError(f"bKash did not start the payment: {data.get('statusMessage') or 'no reason given'}")
        return Checkout(payment_id=str(data["paymentID"]), checkout_url=str(data["bkashURL"]))

    def execute_payment(self, payment_id: str, *, pin: str | None) -> Outcome:
        data = self._post("/tokenized/checkout/execute", {"paymentID": payment_id}, token=self._grant_token())
        status = str(data.get("transactionStatus") or "")
        message = str(data.get("statusMessage") or status or "No answer from bKash")
        if status == "Completed" and data.get("trxID"):
            return Outcome(COMPLETED, trx_id=str(data["trxID"]), message=message)
        if status in ("Failed", "Cancelled", "Expired"):
            return Outcome(FAILED, message=message)
        return Outcome(WAITING, message=f"The payment is not completed on bKash yet ({message}).")

    # ------------------------------------------------------------------ #
    def _grant_token(self) -> str:
        data = self._post(
            "/tokenized/checkout/token/grant",
            {"app_key": self.settings.bkash_app_key, "app_secret": self.settings.bkash_app_secret},
            headers={"username": self.settings.bkash_username, "password": self.settings.bkash_password},
        )
        if not data.get("id_token"):
            raise GatewayError(f"bKash refused the merchant login: {data.get('statusMessage') or 'check the BKASH_* settings'}")
        return str(data["id_token"])

    def _post(self, path: str, body: dict, *, token: str | None = None, headers: dict | None = None) -> dict:
        all_headers = {"Content-Type": "application/json", "Accept": "application/json", **(headers or {})}
        if token:
            all_headers["Authorization"] = token
            all_headers["X-APP-Key"] = self.settings.bkash_app_key
        request = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode("utf-8"), headers=all_headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as error:
            raise GatewayError(f"bKash answered with HTTP {error.code}.") from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise GatewayError("Could not reach bKash. Check the internet connection and try again.") from error
        except ValueError as error:
            raise GatewayError("bKash sent an answer that could not be read.") from error


def get_gateway():
    """The live sandbox when its settings exist, otherwise the built-in simulator."""
    settings = BkashSettings()
    return LiveBkash(settings) if settings.live else SimulatedBkash()


__all__ = ["get_gateway", "valid_wallet", "SimulatedBkash", "LiveBkash", "GatewayError", "ValidationError"]
