"""Adversarial regression tests: chain-close state gate (charter: SQLite state-gate).

Invariant under attack:
    A chain in a CLOSED status (rejected / refuted / closed) is a terminal
    lifecycle state. No legal transition may silently rewrite one closed
    status into another, and no re-close may succeed or append duplicate events.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import CLOSED_CHAIN_STATUSES, GateError, Store


def _chain_status(store: Store, slug: str, cid: str) -> str:
    for c in store.chains(slug):
        if c["cid"] == cid:
            return c["status"]
    raise AssertionError(f"chain {cid} missing from {slug}")


def _chain_close_event_count(store: Store, slug: str) -> int:
    row = store.conn.execute(
        "SELECT COUNT(*) FROM events WHERE engagement=? AND action='chain-close'",
        (slug,),
    ).fetchone()
    return int(row[0])


class ChainCloseGateTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.store = Store(Path(self._td.name) / "adv_chain.db")
        self.addCleanup(self.store.close)
        self.store.init_engagement("eng1", domain="security", title="chain gate")

    def _new_chain(self, cid: str, status: str = "proposed") -> None:
        self.store.add_chain("eng1", ["step one", "step two"], cid=cid,
                             title=f"chain {cid}", status=status)

    def test_refuted_chain_cannot_be_silently_rewritten_to_closed(self):
        """A refuted chain is terminal: close_chain must refuse, not overwrite."""
        self._new_chain("CHAIN-01", status="refuted")
        with self.assertRaises(GateError):
            self.store.close_chain("eng1", "CHAIN-01", status="closed",
                                   reason="wrapping up a refuted chain")
        self.assertEqual(_chain_status(self.store, "eng1", "CHAIN-01"), "refuted")

    def test_closed_chain_cannot_be_reclosed_as_rejected(self):
        """closed -> rejected is a backward rewrite of terminal history."""
        self._new_chain("CHAIN-02", status="closed")
        with self.assertRaises(GateError):
            self.store.close_chain("eng1", "CHAIN-02", status="rejected",
                                   reason="second thoughts about closure")
        self.assertEqual(_chain_status(self.store, "eng1", "CHAIN-02"), "closed")

    def test_reclosing_closed_chain_appends_no_duplicate_event(self):
        """A rejected re-close must not log a second chain-close event."""
        self._new_chain("CHAIN-03", status="closed")
        before = _chain_close_event_count(self.store, "eng1")
        with self.assertRaises(GateError):
            self.store.close_chain("eng1", "CHAIN-03", status="closed",
                                   reason="closing it again by accident")
        after = _chain_close_event_count(self.store, "eng1")
        self.assertEqual(
            after,
            before,
            "re-closing an already-closed chain appended a duplicate chain-close audit event",
        )

    def test_active_chain_close_still_succeeds(self):
        """The gate must not break the legal active -> closed transition."""
        for idx, status in enumerate(("proposed", "open", "blocked"), start=1):
            cid = f"CHAIN-1{CLOSED_CHAIN_STATUSES.index('closed')}{idx}"
            self._new_chain(cid, status=status)
            self.store.close_chain("eng1", cid, status="closed",
                                   reason=f"closing active {status} chain")
            self.assertEqual(_chain_status(self.store, "eng1", cid), "closed")

    def test_unknown_cid_error_takes_priority_over_blank_reason(self):
        """Missing-chain must be reported even when the reason is blank."""
        with self.assertRaises(GateError) as cm:
            self.store.close_chain("eng1", "CHAIN-99", status="closed", reason="   ")
        self.assertIn("no chain", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
