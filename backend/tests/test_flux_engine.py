from flux_engine import FluxEngine, FluxRisk


def test_flux_comparison():
    engine = FluxEngine(materiality_threshold=100.0)

    current = {
        "Cash": {"net": 1200.0, "type": "Asset"},
        "Sales": {"net": -5000.0, "type": "Revenue"},
        "NewAccount": {"net": 100.0, "type": "Asset"},
    }

    prior = {
        "Cash": {"net": 1000.0, "type": "Asset"},
        "Sales": {"net": -4000.0, "type": "Revenue"},
        "OldAccount": {
            "net": 200.0,
            "type": "Liability",
        },  # Positive liability? usually credit (negative), but let's assume net logic handles it
    }

    result = engine.compare(current, prior)

    assert result.total_items == 4

    # Check Cash (Delta +200) -> Material (>100) -> Medium Risk
    cash_item = next(i for i in result.items if i.account_name == "Cash")
    assert cash_item.delta_amount == 200.0
    assert cash_item.risk_level == FluxRisk.MEDIUM

    # Check NewAccount (New) -> Material (100 >= 100) -> High Risk
    new_item = next(i for i in result.items if i.account_name == "NewAccount")
    assert new_item.is_new_account
    assert new_item.risk_level == FluxRisk.MEDIUM or new_item.risk_level == FluxRisk.HIGH
    # Logic check: is_new or is_removed -> High risk if material. 100 >= 100 -> Material. So High.
    assert new_item.risk_level == FluxRisk.HIGH

    # Check OldAccount (Removed) -> Material (200) -> High Risk
    old_item = next(i for i in result.items if i.account_name == "OldAccount")
    assert old_item.is_removed_account
    assert old_item.risk_level == FluxRisk.HIGH


def test_sign_flip():
    engine = FluxEngine(materiality_threshold=10.0)
    current = {"Test": {"net": 50.0, "type": "Asset"}}
    prior = {"Test": {"net": -50.0, "type": "Asset"}}

    result = engine.compare(current, prior)
    item = result.items[0]

    assert item.has_sign_flip
    assert item.risk_level == FluxRisk.HIGH


def test_near_zero_prior_delta_percent_nulled():
    """Near-zero prior should produce delta_percent=None in to_dict output."""
    engine = FluxEngine(materiality_threshold=0.0)
    current = {"Acct": {"net": 500.0, "type": "Asset"}}
    prior = {"Acct": {"net": 0.001, "type": "Asset"}}

    result = engine.compare(current, prior)
    result_dict = result.to_dict()

    acct = next(i for i in result_dict["items"] if i["account"] == "Acct")
    # Near-zero prior should produce None delta_percent (not inflated percentage)
    assert acct["delta_percent"] is None


def test_near_zero_no_false_sign_flip():
    """Near-zero balances should not trigger false sign flip."""
    engine = FluxEngine(materiality_threshold=0.0)
    current = {"Acct": {"net": -100.0, "type": "Asset"}}
    prior = {"Acct": {"net": 0.001, "type": "Asset"}}

    result = engine.compare(current, prior)
    item = result.items[0]
    # 0.001 is below NEAR_ZERO, so sign flip should NOT trigger
    assert item.has_sign_flip is False


def test_an_unchanged_account_is_not_a_variance_when_no_threshold_is_set():
    """100 to 100 is a change of 0, which is not "at least 0"; 100 to 110 is a change of 10."""
    prior = {"Same": {"net": 100.0, "type": "Asset"}, "Moved": {"net": 100.0, "type": "Asset"}}
    current = {"Same": {"net": 100.0, "type": "Asset"}, "Moved": {"net": 110.0, "type": "Asset"}}

    result = FluxEngine(materiality_threshold=0.0).compare(current, prior)
    items = {i.account_name: i for i in result.items}
    assert items["Same"].risk_level == FluxRisk.LOW
    assert items["Same"].variance_indicators == []
    assert items["Moved"].risk_level == FluxRisk.MEDIUM
    assert result.medium_risk_count == 1


def test_a_contra_account_is_read_on_its_own_balance():
    """Returns 10 to 20 Dr are +10 (100%); accumulated depreciation 100 to 150 Cr is +50 (50%)."""
    prior = {
        "Sales Returns": {"net": 10.0, "type": "Revenue"},
        "Accumulated Depreciation": {"net": -100.0, "type": "Asset"},
    }
    current = {
        "Sales Returns": {"net": 20.0, "type": "Revenue"},
        "Accumulated Depreciation": {"net": -150.0, "type": "Asset"},
    }

    items = {i.account_name: i for i in FluxEngine(materiality_threshold=1.0).compare(current, prior).items}
    returns, depreciation = items["Sales Returns"], items["Accumulated Depreciation"]
    assert (returns.display_change_amount, returns.display_change_percent) == (10.0, 100.0)
    assert (depreciation.display_change_amount, depreciation.display_change_percent) == (50.0, 50.0)
