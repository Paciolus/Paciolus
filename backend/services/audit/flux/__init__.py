"""
Flux + Recon domain package.

Per-tool layout for the flux/recon analysis pair:
  - `analysis.py` — `FluxEngine`, `FluxResult`, `FluxItem`, `FluxRisk`,
    `NEAR_ZERO`. `backend/flux_engine.py` is a shim over it.
  - `recon.py` — `ReconEngine`, `ReconResult`, `ReconScore`, `RiskBand`.
    `backend/recon_engine.py` is a shim over it.

Both `backend/flux_engine.py` and `backend/recon_engine.py` re-export the
public APIs for backward compatibility — existing
`from flux_engine import ...` and `from recon_engine import ...`
statements continue to work. New code should import from the per-tool
package directly.

The orchestrator is `services/audit/flux_service.py`, outside this package.
"""
