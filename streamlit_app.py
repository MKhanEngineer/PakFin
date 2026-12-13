"""Streamlit entrypoint for PakFin's local historical price search."""

from pakfin.data.csv_loader import load_historical_dataset
from pakfin.providers.financial_data import FinancialDataProvider
from pakfin.ui.views import render_historical_search


def main(provider: FinancialDataProvider | None = None) -> None:
    import streamlit as st

    dataset = load_historical_dataset()
    # No concrete production provider is selected in the MVP configuration.
    render_historical_search(st, dataset, provider=provider)


if __name__ == "__main__":
    main()
