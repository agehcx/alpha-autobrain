"""
brain_client.py — Lightweight client for the WorldQuant Brain platform API.

Provides:
    BrainClient        — authentication + simulation submission + result retrieval
    SimulationResult   — handle to a running/finished simulation

Auth methods (priority): direct args -> credentials_file -> ~/.brain_credentials -> interactive prompt.
"""

from __future__ import annotations

import json
import os
import time
from getpass import getpass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from typing import Any, Dict, List, Optional

import requests

BRAIN_API_URL = "https://api.worldquantbrain.com"

DEFAULT_SETTINGS: Dict[str, Any] = {
    "instrumentType": "EQUITY",
    "region": "USA",
    "universe": "TOP3000",
    "delay": 1,
    "decay": 15,
    "neutralization": "SUBINDUSTRY",
    "truncation": 0.08,
    "maxTrade": "ON",
    "pasteurization": "ON",
    "testPeriod": "P1Y6M",
    "unitHandling": "VERIFY",
    "nanHandling": "OFF",
    "language": "FASTEXPR",
    "visualization": False,
}


class BrainError(Exception):
    """Raised for authentication and API errors."""


class SimulationResult:
    """
    Handle returned by ``BrainClient.simulate``.

    Attributes
    ----------
    alpha_id : Optional[str]
        Populated after ``wait()`` completes.
    progress_url : str
        URL used to poll simulation progress.
    """

    def __init__(self, client: "BrainClient", progress_url: str, expression: str = ""):
        self._client = client
        self.progress_url = progress_url
        self.expression = expression
        self.alpha_id: Optional[str] = None
        self._result: Optional[Dict[str, Any]] = None

    def wait(self, verbose: bool = True, poll_interval: float = 2.0) -> Dict[str, Any]:
        """
        Poll until the simulation finishes. Respects the ``Retry-After`` header.

        Returns the final simulation JSON payload.
        """
        while True:
            resp = self._client._session.get(self.progress_url)
            retry_after = resp.headers.get("Retry-After")

            if retry_after:
                # Still running — Brain tells us how long to wait.
                wait_for = float(retry_after)
                if verbose:
                    print(f"  ...simulating, retry in {wait_for:.1f}s")
                time.sleep(wait_for)
                continue

            # No Retry-After => simulation is finished (or errored).
            if resp.status_code != 200:
                raise BrainError(
                    f"Simulation failed [{resp.status_code}]: {resp.text}"
                )

            payload = resp.json()
            status = payload.get("status")
            if status in ("ERROR", "FAIL", "FAILED"):
                msg = payload.get("message") or payload.get("status")
                raise BrainError(f"Simulation error: {msg}\n{json.dumps(payload, indent=2)}")

            self.alpha_id = payload.get("alpha")
            self._result = payload
            if verbose:
                print(f"  done -> alpha_id={self.alpha_id}")
            return payload

            # (loop only continues via the Retry-After branch above)

    def get_alpha(self, alpha_id: Optional[str] = None) -> Dict[str, Any]:
        """Fetch full alpha details. Call after ``wait()``."""
        return self._client.get_alpha(alpha_id or self.alpha_id)

    def get_pnl(self, poll_interval: float = 2.0) -> Dict[str, Any]:
        """Fetch the PnL record set for this alpha. Call after ``wait()``."""
        return self._client.get_pnl(self.alpha_id, poll_interval=poll_interval)

    def get_recordset(self, record_set_name: str) -> Dict[str, Any]:
        return self._client.get_recordset(self.alpha_id, record_set_name)


class BrainClient:
    """Client for the WorldQuant Brain API."""

    def __init__(
        self,
        email: Optional[str] = None,
        password: Optional[str] = None,
        credentials_file: Optional[str] = None,
    ):
        self.email = email
        self.password = password
        self.credentials_file = credentials_file
        self._session = requests.Session()
        self._authenticated = False

    # ------------------------------------------------------------------ #
    # Authentication
    # ------------------------------------------------------------------ #
    @classmethod
    def login(
        cls,
        email: Optional[str] = None,
        password: Optional[str] = None,
        credentials_file: Optional[str] = None,
    ) -> "BrainClient":
        """Create a client and authenticate in one step."""
        client = cls(email=email, password=password, credentials_file=credentials_file)
        client.authenticate()
        return client

    def _resolve_credentials(self) -> tuple[str, str]:
        # 1. direct args
        if self.email and self.password:
            return self.email, self.password

        # 2. explicit credentials_file, then 3. default ~/.brain_credentials
        for path in (self.credentials_file, "~/.brain_credentials"):
            if not path:
                continue
            expanded = os.path.expanduser(path)
            if os.path.exists(expanded):
                with open(expanded) as fh:
                    data = json.load(fh)
                if isinstance(data, list) and len(data) >= 2:
                    return data[0], data[1]
                raise BrainError(
                    f"Credentials file {expanded} must be a JSON array "
                    '["email", "password"].'
                )

        # 4. interactive prompt
        email = self.email or input("Brain email: ").strip()
        password = self.password or getpass("Brain password: ")
        return email, password

    def authenticate(self) -> None:
        """Sign in via HTTP Basic Auth and obtain a session token."""
        email, password = self._resolve_credentials()
        resp = self._session.post(
            f"{BRAIN_API_URL}/authentication",
            auth=(email, password),
        )

        if resp.status_code == 201:
            self._authenticated = True
        elif resp.status_code == 401:
            # Biometric / persona re-auth may be required.
            raise BrainError(
                "Authentication failed (401). Check credentials, or complete "
                "any required re-auth at https://platform.worldquantbrain.com/"
            )
        else:
            raise BrainError(
                f"Authentication failed [{resp.status_code}]: {resp.text}"
            )

    def _ensure_auth(self) -> None:
        if not self._authenticated:
            self.authenticate()

    # ------------------------------------------------------------------ #
    # Simulation
    # ------------------------------------------------------------------ #
    def simulate(
        self,
        expression: str,
        settings: Optional[Dict[str, Any]] = None,
        wait: bool = False,
        verbose: bool = False,
    ) -> SimulationResult:
        """
        Submit an alpha expression for simulation.

        Parameters
        ----------
        expression : str
            The alpha expression (FASTEXPR).
        settings : dict, optional
            Overrides merged on top of ``DEFAULT_SETTINGS``.
        wait : bool
            If True, block until completion before returning.
        verbose : bool
            Pass-through to ``SimulationResult.wait`` when ``wait=True``.

        Returns
        -------
        SimulationResult
        """
        self._ensure_auth()

        merged = {**DEFAULT_SETTINGS, **(settings or {})}
        payload = {
            "type": "REGULAR",
            "settings": merged,
            "regular": expression,
        }

        # Submit, backing off when the account's concurrent-simulation slots
        # are full (HTTP 429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED).
        backoff = 5.0
        while True:
            resp = self._session.post(f"{BRAIN_API_URL}/simulations", json=payload)
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                wait_for = float(retry_after) if retry_after else backoff
                time.sleep(wait_for)
                backoff = min(backoff * 1.5, 30.0)  # cap the backoff
                continue
            if resp.status_code not in (200, 201):
                raise BrainError(
                    f"Simulation submission failed [{resp.status_code}]: {resp.text}"
                )
            break

        progress_url = resp.headers.get("Location")
        if not progress_url:
            raise BrainError(
                f"No Location header in simulation response: {resp.text}"
            )

        sim = SimulationResult(self, progress_url, expression=expression)
        if wait:
            sim.wait(verbose=verbose)
        return sim

    def simulate_multi(
        self,
        items: List[Dict[str, Any]],
        poll_interval: float = 3.0,
    ) -> List[Dict[str, Any]]:
        """
        Submit up to 10 expressions in ONE simulation slot (Brain multi-sim).

        ``items`` is a list of ``{"expression": str, "settings": dict}``.
        Returns one result dict per item, in order:
            {"expression", "alpha_id", "status", "error"}

        This is the fast path: 10 alphas share a single concurrent slot
        instead of being run one-after-another.
        """
        self._ensure_auth()
        if not items:
            return []

        payload = []
        for it in items:
            merged = {**DEFAULT_SETTINGS, **(it.get("settings") or {})}
            payload.append(
                {"type": "REGULAR", "settings": merged, "regular": it["expression"]}
            )

        # Submit (list payload), backing off on the concurrent-slot 429.
        backoff = 5.0
        while True:
            resp = self._session.post(f"{BRAIN_API_URL}/simulations", json=payload)
            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else backoff)
                backoff = min(backoff * 1.5, 30.0)
                continue
            if resp.status_code not in (200, 201):
                # Whole batch rejected — mark every item with the error.
                err = f"batch submit failed [{resp.status_code}]: {resp.text}"
                return [
                    {"expression": it["expression"], "alpha_id": "",
                     "status": "ERROR", "error": err}
                    for it in items
                ]
            break

        progress_url = resp.headers.get("Location")
        if not progress_url:
            err = f"No Location header: {resp.text}"
            return [
                {"expression": it["expression"], "alpha_id": "",
                 "status": "ERROR", "error": err}
                for it in items
            ]

        # Poll the parent until the batch finishes.
        while True:
            r = self._session.get(progress_url)
            retry_after = r.headers.get("Retry-After")
            if retry_after:
                time.sleep(float(retry_after) or poll_interval)
                continue
            if r.status_code != 200:
                err = f"batch poll failed [{r.status_code}]: {r.text}"
                return [
                    {"expression": it["expression"], "alpha_id": "",
                     "status": "ERROR", "error": err}
                    for it in items
                ]
            parent = r.json()
            break

        child_ids = parent.get("children", [])

        # Resolve each child simulation -> alpha id (or its error).
        results: List[Dict[str, Any]] = []
        for idx, it in enumerate(items):
            expr = it["expression"]
            if idx >= len(child_ids):
                results.append({"expression": expr, "alpha_id": "",
                                "status": "ERROR", "error": "no child id returned"})
                continue
            child_id = child_ids[idx]
            try:
                child = self._get_child_sim(child_id, poll_interval)
                status = child.get("status", "")
                if status in ("ERROR", "FAIL", "FAILED"):
                    results.append({"expression": expr, "alpha_id": "",
                                    "status": "ERROR",
                                    "error": child.get("message", status)})
                else:
                    results.append({"expression": expr,
                                    "alpha_id": child.get("alpha", ""),
                                    "status": "OK", "error": ""})
            except BrainError as exc:
                results.append({"expression": expr, "alpha_id": "",
                                "status": "ERROR", "error": str(exc)})
        return results

    def _get_child_sim(self, child_id: str, poll_interval: float = 3.0) -> Dict[str, Any]:
        """Fetch a child simulation, polling if it is not finished yet."""
        url = f"{BRAIN_API_URL}/simulations/{child_id}"
        while True:
            r = self._session.get(url)
            retry_after = r.headers.get("Retry-After")
            if retry_after:
                time.sleep(float(retry_after) or poll_interval)
                continue
            if r.status_code != 200:
                raise BrainError(f"child sim {child_id} failed [{r.status_code}]: {r.text}")
            return r.json()

    # ------------------------------------------------------------------ #
    # Result retrieval
    # ------------------------------------------------------------------ #
    def get_alpha(self, alpha_id: str) -> Dict[str, Any]:
        """Fetch alpha details by ID."""
        self._ensure_auth()
        if not alpha_id:
            raise BrainError("alpha_id is required (did the simulation finish?)")
        resp = self._session.get(f"{BRAIN_API_URL}/alphas/{alpha_id}")
        if resp.status_code != 200:
            raise BrainError(f"get_alpha failed [{resp.status_code}]: {resp.text}")
        return resp.json()

    def get_recordset(
        self, alpha_id: str, record_set_name: str, poll_interval: float = 2.0
    ) -> Dict[str, Any]:
        """
        Fetch a named record set for an alpha (e.g. 'pnl', 'yearly-stats').

        Record sets may be generated lazily; this respects ``Retry-After``.
        """
        self._ensure_auth()
        if not alpha_id:
            raise BrainError("alpha_id is required")
        url = f"{BRAIN_API_URL}/alphas/{alpha_id}/recordsets/{record_set_name}"
        while True:
            resp = self._session.get(url)
            retry_after = resp.headers.get("Retry-After")
            if retry_after:
                time.sleep(float(retry_after) or poll_interval)
                continue
            if resp.status_code != 200:
                raise BrainError(
                    f"get_recordset({record_set_name}) failed "
                    f"[{resp.status_code}]: {resp.text}"
                )
            return resp.json()

    def get_pnl(self, alpha_id: str, poll_interval: float = 2.0) -> Dict[str, Any]:
        """Fetch the PnL record set for an alpha."""
        return self.get_recordset(alpha_id, "pnl", poll_interval=poll_interval)

    # ------------------------------------------------------------------ #
    # Submission (outward action — submits an alpha to Brain for checks)
    # ------------------------------------------------------------------ #
    def submit_alpha(self, alpha_id: str, poll_interval: float = 5.0) -> Dict[str, Any]:
        """
        Submit an alpha to Brain for the submission checks.

        This is an outward-facing action that consumes a submission slot.
        Polls (respecting ``Retry-After``) until the checks resolve and
        returns the final payload.
        """
        self._ensure_auth()
        if not alpha_id:
            raise BrainError("alpha_id is required to submit")

        url = f"{BRAIN_API_URL}/alphas/{alpha_id}/submit"
        resp = self._session.post(url)
        if resp.status_code not in (200, 201):
            raise BrainError(
                f"submit_alpha failed [{resp.status_code}]: {resp.text}"
            )

        # Poll the submit endpoint until checks finish.
        while True:
            resp = self._session.get(url)
            retry_after = resp.headers.get("Retry-After")
            if retry_after:
                time.sleep(float(retry_after) or poll_interval)
                continue
            if resp.status_code not in (200, 201):
                raise BrainError(
                    f"submit_alpha poll failed [{resp.status_code}]: {resp.text}"
                )
            return resp.json() if resp.text else {"alpha": alpha_id, "status": "SUBMITTED"}

    # ------------------------------------------------------------------ #
    # Inventory: list your own alphas
    # ------------------------------------------------------------------ #
    def list_alphas(
        self, limit: int = 50, offset: int = 0, extra_params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Fetch one page of your alphas. Returns the raw ``{count, results}`` JSON.

        ``extra_params`` may include Brain filters, e.g.
        ``{"status": "UNSUBMITTED", "order": "-dateCreated"}``.
        """
        self._ensure_auth()
        params = {"limit": limit, "offset": offset}
        if extra_params:
            params.update(extra_params)
        resp = self._session.get(f"{BRAIN_API_URL}/users/self/alphas", params=params)
        if resp.status_code != 200:
            raise BrainError(f"list_alphas failed [{resp.status_code}]: {resp.text}")
        return resp.json()

    def get_all_alphas(
        self, page_size: int = 100, extra_params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Page through and return *every* alpha on your account."""
        all_alphas: List[Dict[str, Any]] = []
        offset = 0
        while True:
            page = self.list_alphas(limit=page_size, offset=offset, extra_params=extra_params)
            results = page.get("results", [])
            all_alphas.extend(results)
            count = page.get("count", 0)
            offset += page_size
            if offset >= count or not results:
                break
        return all_alphas

    # ------------------------------------------------------------------ #
    # Data fields (the building blocks for generating alphas)
    # ------------------------------------------------------------------ #
    def get_datafields(
        self,
        region: str = "USA",
        delay: int = 1,
        universe: str = "TOP3000",
        data_type: str = "MATRIX",
        search: str = "",
        page_size: int = 50,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Page through the data fields available for a region/universe.

        Each item has an ``id`` (the field name you use in expressions) plus
        metadata. ``limit`` caps how many are returned (None = all).
        """
        self._ensure_auth()
        fields: List[Dict[str, Any]] = []
        offset = 0
        while True:
            params = {
                "region": region,
                "delay": delay,
                "universe": universe,
                "type": data_type,
                "limit": page_size,
                "offset": offset,
            }
            if search:
                params["search"] = search
            resp = self._session.get(f"{BRAIN_API_URL}/data-fields", params=params)
            if resp.status_code != 200:
                raise BrainError(f"get_datafields failed [{resp.status_code}]: {resp.text}")
            payload = resp.json()
            results = payload.get("results", [])
            fields.extend(results)
            count = payload.get("count", 0)
            offset += page_size
            if limit and len(fields) >= limit:
                return fields[:limit]
            if offset >= count or not results:
                break
        return fields
