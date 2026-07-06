from app.services.accounting_platforms import build_accounting_platform_profile


def test_detects_exact_platform_from_document_name() -> None:
    result = build_accounting_platform_profile(
        uploaded_documents=[{"filename": "exact_purchase_invoice.pdf"}]
    )

    assert result["selected_platform"] == "exact"
    assert result["supports_accountant_collaboration"] is True
    assert "quickbooks" in result["supported_platforms"]


def test_generic_profile_is_connector_neutral() -> None:
    result = build_accounting_platform_profile(
        uploaded_documents=[{"filename": "invoice.pdf"}]
    )

    assert result["selected_platform"] == "generic_cloud_erp"
    assert result["connector_contract"]["capabilities"]


def test_quickbooks_profile_exposes_vendor_bill_mock_contract() -> None:
    result = build_accounting_platform_profile(
        uploaded_documents=[{"filename": "quickbooks_us_invoice.pdf"}]
    )

    contract = result["connector_contract"]

    assert result["selected_platform"] == "quickbooks"
    assert contract["draft_object"] == "Bill"
    assert "create_vendor_bill_draft" in contract["capabilities"]
    assert "validate_vendor_bill_payload" in contract["capabilities"]
    assert "sync_bill_payment_status" in contract["capabilities"]
    assert "vendor_ref" in contract["required_fields"]
    assert contract["status_sync"]["source_object"] == "BillPayment"
    assert "paid" in contract["status_sync"]["tracked_states"]
    assert contract["posting_payload_validation"]["line_required_fields"] == [
        "amount",
        "account_ref",
    ]
