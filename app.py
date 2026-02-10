"""
AI Trader — Streamlit entry point. Run with:

    streamlit run app.py

Then open the URL (e.g. http://localhost:8501) in your browser.
Business logic lives in ai_trader (app_logic, ui).
"""

import json
from datetime import datetime

import pandas as pd
import streamlit as st

from ai_trader.data import ensure_db, get_cached_prices
from ai_trader.db import (
    archive_prediction,
    delete_tracked_prediction,
    get_accuracy_stats,
    get_prediction_snapshots_by_day,
    get_tracked_prediction,
    list_archived_predictions,
    list_tracked_predictions,
    restore_prediction,
)
from ai_trader.app_logic import (
    refresh_watchlist_cache,
    create_prediction,
    refresh_data_for_symbols,
    resolve_past_due_predictions,
    backfill_predictions_for_missing_days,
)
from ai_trader.ui import bubble_style, build_prediction_display_rows, format_date_range

st.set_page_config(page_title="AI Trader", layout="wide")

ensure_db()

# Layout and display constants (single place to tweak)
TABLE_COLUMNS = (2.5, 0.8, 1.5, 1.5, 0.5, 1.2)
CHART_TAIL = 120
OHLC_PREVIEW_ROWS = 60
LOG_PAGE_SIZE = 20


def _clear_modals() -> None:
    """Clear modal/dialog state so only one dialog can show after rerun."""
    for key in ("show_log", "show_analytics", "detail_id", "detail_symbol"):
        st.session_state.pop(key, None)


# Startup: refresh cache and resolve any past-due predictions (once per session)
if "cache_refreshed" not in st.session_state:
    refresh_watchlist_cache()
    result = resolve_past_due_predictions()
    if result["unresolvable"]:
        st.session_state["resolve_message"] = (
            f"{len(result['unresolvable'])} prediction(s) could not be resolved (insufficient price data)."
        )
    st.session_state["cache_refreshed"] = True

# ---------------------------------------------------------------------------
# 1. Header
# ---------------------------------------------------------------------------
st.title("AI Trader")
st.divider()

# ---------------------------------------------------------------------------
# 2. Create prediction section (fragment: interactions here don't rerun footer/table)
# ---------------------------------------------------------------------------
st.session_state.setdefault("ticker_input", "")


def _is_valid_ticker(symbol: str) -> tuple[bool, str]:
    """Return (valid, error_message). Ticker: non-empty, 1–15 chars, letters/numbers only."""
    s = (symbol or "").strip().upper()
    if not s:
        return False, "Please enter a ticker symbol."
    if len(s) > 15:
        return False, "Ticker symbol is too long."
    if not s.replace(".", "").replace("-", "").isalnum():
        return False, "Please enter a valid ticker symbol (e.g. AAPL, MSFT)."
    return True, ""


# Horizon options for dropdown; keys must match db.HORIZON_DAYS and model horizons.
HORIZON_OPTIONS = [
    ("1 week", "1w"),
    ("2 weeks", "2w"),
    ("1 month", "1mo"),
    ("2 months", "2mo"),
    ("3 months", "3mo"),
]


@st.fragment
def _create_prediction_section():
    """Create-prediction UI. In a fragment so typing/selecting only reruns this block, not the footer (avoids Log opening)."""
    _with_l, col_center, _with_r = st.columns([1, 2, 1])
    with col_center:
        st.subheader("Create Prediction")
        # One row: symbol input | timeframe | Get Prediction
        _ticker_col, _horizon_col, _btn_col = st.columns([1, 1, 1])
        with _ticker_col:
            st.text_input(
                "Ticker",
                placeholder="e.g. AAPL, MSFT",
                key="ticker_input",
                label_visibility="collapsed",
            )
        with _horizon_col:
            st.selectbox(
                "Timeframe",
                range(len(HORIZON_OPTIONS)),
                format_func=lambda i: HORIZON_OPTIONS[i][0],
                label_visibility="collapsed",
                key="horizon_select",
            )
        with _btn_col:
            get_clicked = st.button("Get Prediction", key="create_prediction_btn")

    _horizon_idx = st.session_state.get("horizon_select", 2)
    _horizon_idx = max(0, min(int(_horizon_idx), len(HORIZON_OPTIONS) - 1))
    selected_horizon = HORIZON_OPTIONS[_horizon_idx][1]
    selected = st.session_state.get("ticker_input", "")
    _last_msg = st.session_state.pop("last_prediction_message", None)
    if _last_msg:
        st.success(_last_msg)
    symbol = (selected or "").strip().upper()

    if get_clicked:
        valid, err = _is_valid_ticker(symbol)
        if not valid:
            st.error(err)
        elif symbol:
            with st.status("Prediction in progress", expanded=True) as status:
                step = st.empty()

                def report(msg: str) -> None:
                    step.write(msg)

                out = create_prediction(symbol, horizon=selected_horizon, status_callback=report)
                if out["success"]:
                    status.update(label="Done!", state="complete")
                    step.write("")
                    st.session_state["last_prediction_message"] = out["message"]
                    _clear_modals()
                    st.rerun()
                else:
                    status.update(label="Could not get prediction", state="error")
                    step.write("")
                    st.error(out["message"])


_create_prediction_section()

# ---------------------------------------------------------------------------
# 3. Predictions table
# ---------------------------------------------------------------------------
predictions = list_tracked_predictions()

if not predictions:
    st.info("No predictions yet. Enter a ticker above and click **Get prediction** to add one.")
    st.stop()

rows = build_prediction_display_rows(predictions)
df_display = pd.DataFrame(rows)

# If user toggled "Expand all", clear detail dialog state so we don't re-open the
# Advanced tab when they closed it by clicking outside. Do this before reading
# detail_symbol so the variable reflects cleared state.
_expand_current = st.session_state.get("expand_all_toggle", False)
_expand_prev = st.session_state.get("expand_all_toggle_prev")
if _expand_prev is not None and _expand_current != _expand_prev:
    _clear_modals()
st.session_state["expand_all_toggle_prev"] = _expand_current

detail_symbol = st.session_state.get("detail_symbol")


def _render_stored_features(pred: dict) -> None:
    """Render 'Features at prediction time' section in Advanced modal (self-improving)."""
    st.subheader("Features at prediction time")
    if pred.get("features_json"):
        try:
            features = json.loads(pred["features_json"])
            if features:
                st.caption("Feature vector stored when this prediction was created (for logging and backtest).")
                df_f = pd.DataFrame([features]).T.rename(columns={0: "Value"})
                st.dataframe(df_f, use_container_width=True, height=min(400, 50 + len(features) * 22))
            else:
                st.caption("No features recorded.")
        except Exception:
            st.caption("Could not parse stored features.")
    else:
        st.caption("Not recorded (prediction created before this was added).")
    if pred.get("feature_set_version"):
        st.caption(f"Feature set version: **{pred['feature_set_version']}**")


@st.dialog("Prediction detail", width="large")
def show_detail(sym: str, prediction_id: int = None):
    st.subheader(sym)
    cached = get_cached_prices(sym)
    if cached is not None and not cached.empty:
        close_col = "close" if "close" in cached.columns else "Close"
        if close_col in cached.columns:
            st.line_chart(cached[[close_col]].tail(CHART_TAIL))
        with st.expander("OHLC data"):
            st.dataframe(cached.tail(OHLC_PREVIEW_ROWS), use_container_width=True)
    else:
        st.info("No cached data for this symbol.")
    if prediction_id is not None:
        by_day = get_prediction_snapshots_by_day(prediction_id)
        if by_day:
            df_conf = pd.DataFrame(by_day)
            df_conf["day"] = pd.to_datetime(df_conf["day"])
            df_conf = df_conf.set_index("day").sort_index()
            st.subheader("Updated prediction over time")
            st.caption("Average confidence per day (each time you refresh or load the page).")
            st.line_chart(df_conf[["avg_confidence"]].rename(columns={"avg_confidence": "Avg confidence %"}))
        else:
            st.caption("No history yet. Refresh or load the page to record confidence over time.")
        pred = get_tracked_prediction(prediction_id)
        if pred:
            _render_stored_features(pred)
    if st.button("Close"):
        _clear_modals()
        st.rerun()


@st.dialog("Analytics", width="large")
def _show_analytics_modal():
    """Analytics: counts, distribution, accuracy (resolved). TODO: hook into self-improvement (Phase D — accuracy as features in model/training)."""
    active = list_tracked_predictions()
    archived = list_archived_predictions()
    all_preds = active + archived
    acc = get_accuracy_stats()

    _a, _b, _c = st.columns(3)
    with _a:
        st.metric("Active predictions", len(active))
    with _b:
        st.metric("Archived", len(archived))
    with _c:
        if acc["total_resolved"] > 0:
            st.metric("Accuracy (resolved)", f"{acc['accuracy_pct']}%", f"{acc['correct']}/{acc['total_resolved']}")
        else:
            st.metric("Accuracy (resolved)", "—", "Resolve past-due to see")

    if all_preds:
        st.subheader("Distribution", anchor=False)
        by_symbol = pd.Series({s: sum(1 for p in all_preds if p["symbol"] == s) for s in {p["symbol"] for p in all_preds}}).sort_values(ascending=True)
        if not by_symbol.empty:
            st.bar_chart(by_symbol.rename("Predictions"))
        by_horizon = {}
        for p in all_preds:
            h = p.get("horizon") or "—"
            by_horizon[h] = by_horizon.get(h, 0) + 1
        by_horizon_ser = pd.Series(by_horizon).sort_index()
        if not by_horizon_ser.empty:
            st.caption("By horizon")
            st.bar_chart(by_horizon_ser.rename("Predictions"))
        confidences = [float(p.get("confidence") or 0) for p in all_preds]
        if confidences:
            st.caption("Initial confidence %")
            st.bar_chart(pd.Series(confidences).value_counts().sort_index().rename("Count"))
    else:
        st.caption("No predictions yet. Create some to see analytics.")

    st.subheader("Accuracy", anchor=False)
    if acc["total_resolved"] > 0:
        st.write(f"Overall: **{acc['accuracy_pct']}%** correct ({acc['correct']} of {acc['total_resolved']} resolved).")
        if acc["by_symbol"]:
            st.caption("By symbol")
            sym_df = pd.DataFrame([
                {"Symbol": k, "Correct": v["correct"], "Total": v["total"], "Accuracy %": v["pct"]}
                for k, v in acc["by_symbol"].items()
            ])
            st.dataframe(sym_df, use_container_width=True, hide_index=True)
        if acc["by_horizon"]:
            st.caption("By horizon")
            hor_df = pd.DataFrame([
                {"Horizon": k, "Correct": v["correct"], "Total": v["total"], "Accuracy %": v["pct"]}
                for k, v in acc["by_horizon"].items()
            ])
            st.dataframe(hor_df, use_container_width=True, hide_index=True)
    else:
        st.caption("Predictions past their end date are resolved automatically on load or Refresh. Accuracy will appear here once you have resolved predictions.")

    st.caption("This data is not yet used by model training.")
    if st.button("Close", key="analytics_close"):
        _clear_modals()
        st.rerun()


@st.dialog("Log — Archived predictions", width="large")
def _show_log_modal():
    """Show archived predictions with pagination, Restore, and Delete (double confirm)."""
    archived = list_archived_predictions()
    if not archived:
        st.info("No archived predictions. Use **Archive** on a prediction to move it here.")
        if st.button("Close", key="log_close_empty"):
            _clear_modals()
            st.session_state.pop("log_delete_id", None)
            st.rerun()
        return

    page = st.session_state.get("log_page", 0)
    total = len(archived)
    total_pages = max(1, (total + LOG_PAGE_SIZE - 1) // LOG_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * LOG_PAGE_SIZE
    chunk = archived[start : start + LOG_PAGE_SIZE]

    log_delete_id = st.session_state.get("log_delete_id")

    st.caption(f"Showing {start + 1}–{start + len(chunk)} of {total} archived. Use **Restore** to move back to the table.")

    for p in chunk:
        pid = p["id"]
        sym = p["symbol"]
        horizon = p.get("horizon") or "—"
        created = (p.get("created_at") or "")[:10]
        end = (p.get("end_date") or "")[:10]
        date_range = format_date_range(created, end) if (created and end) else "—"
        initial = f"{ (p.get('recommendation') or '').upper() } {p.get('confidence', 0)}%"
        resolved = "—"
        if p.get("resolved_at") is not None and p.get("outcome") is not None:
            resolved = "✓" if p["outcome"] == 1 else "✗"
        archived_at = (p.get("archived_at") or "")[:19].replace("T", " ")

        with st.container():
            if log_delete_id == pid:
                st.warning(f"Permanently delete **{sym}** from the log? This cannot be undone.")
                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button("Confirm delete", key=f"log_del_confirm_{pid}", type="primary"):
                        delete_tracked_prediction(pid)
                        _clear_modals()
                        st.session_state.pop("log_delete_id", None)
                        st.rerun()
                with col_b:
                    if st.button("Cancel", key=f"log_del_cancel_{pid}"):
                        _clear_modals()
                        st.session_state.pop("log_delete_id", None)
                        st.rerun()
            else:
                col_sym, col_hor, col_dates, col_initial, col_res, col_arch, col_act = st.columns([1.2, 0.6, 1.8, 1.2, 0.5, 1.2, 1.2])
                with col_sym:
                    st.markdown(f"**{sym}**")
                with col_hor:
                    st.write(horizon)
                with col_dates:
                    st.caption(date_range)
                with col_initial:
                    st.write(initial)
                with col_res:
                    st.write(resolved)
                with col_arch:
                    st.caption(archived_at)
                with col_act:
                    rcol, dcol = st.columns(2)
                    with rcol:
                        if st.button("Restore", key=f"log_restore_{pid}", type="secondary"):
                            restore_prediction(pid)
                            _clear_modals()
                            st.rerun()
                    with dcol:
                        if st.button("Delete", key=f"log_delete_{pid}", type="secondary"):
                            st.session_state["log_delete_id"] = pid
                            st.rerun()
            st.divider()

    if total_pages > 1:
        st.caption(f"Page {page + 1} of {total_pages}")
        prev_col, _, next_col = st.columns([1, 2, 1])
        with prev_col:
            if st.button("Previous", key="log_prev", disabled=(page == 0)):
                st.session_state["log_page"] = page - 1
                st.rerun()
        with next_col:
            if st.button("Next", key="log_next", disabled=(page >= total_pages - 1)):
                st.session_state["log_page"] = page + 1
                st.rerun()

    if st.button("Close", key="log_close"):
        _clear_modals()
        st.session_state.pop("log_delete_id", None)
        st.session_state.pop("log_page", None)
        st.rerun()


# Card layout: fixed width per card, horizontal scroll when row overflows
CARD_MIN_WIDTH_PX = 300

st.markdown(
    """<style>
    [data-testid="column"] { padding-left: 0.25rem !important; padding-right: 0.25rem !important; }
    /* Ticker expander headers: larger ticker, lighter italic count */
    [data-testid="stExpander"] summary { font-size: 1.1rem !important; }
    [data-testid="stExpander"] summary strong { font-size: 1.5rem !important; font-weight: 400 !important; }
    [data-testid="stExpander"] summary em { font-size: 0.9rem !important; font-weight: 400 !important; font-style: italic !important; color: #6c757d !important; }
    /* Card row: horizontal scroll when many cards */
    [id^="card-row-"] + * { overflow-x: auto !important; overflow-y: hidden; }
    [id^="card-row-"] + * > * { box-sizing: border-box; }
    </style>""",
    unsafe_allow_html=True,
)
_SHOW_TABLE_SECTION_LABEL = False
if _SHOW_TABLE_SECTION_LABEL:
    st.subheader("Predictions")

# Confirmation state for Remove / Archive
confirm_remove_id = st.session_state.get("confirm_remove_id")
confirm_archive_id = st.session_state.get("confirm_archive_id")
today_str = datetime.utcnow().strftime("%Y-%m-%d")

_resolve_msg = st.session_state.pop("resolve_message", None)
if _resolve_msg:
    st.caption(f"ℹ️ {_resolve_msg}")

# Expand / close all toggle (default: True = all rows expanded)
st.checkbox("Expand all", value=st.session_state.get("expand_all_toggle", True), key="expand_all_toggle")

# Group by ticker; each symbol = one expander with a horizontal row of cards
grouped = df_display.groupby("symbol", sort=True)
for symbol, group_df in grouped:
    count = len(group_df)
    # Order by days until prediction (sooner first); non-numeric (e.g. "—") last
    sort_df = group_df.copy()
    sort_df["_sort_days"] = pd.to_numeric(sort_df["Days remaining"], errors="coerce").fillna(9999)
    sort_df = sort_df.sort_values("_sort_days").drop(columns=["_sort_days"])
    row_dicts = sort_df.to_dict("records")

    with st.expander(f"**{symbol}**  ({count})", expanded=st.session_state.get("expand_all_toggle", True)):
        n = len(row_dicts)
        # Scrollable row: inject marker so CSS can set min-width for this row
        st.markdown(
            f'<style>#card-row-{symbol} + * > * {{ min-width: {n * CARD_MIN_WIDTH_PX}px; }}</style>'
            f'<span id="card-row-{symbol}" aria-hidden="true"></span>',
            unsafe_allow_html=True,
        )
        cols = st.columns(n)
        for col, r in zip(cols, row_dicts):
            row_id = int(r["id"])
            sym = r["symbol"]
            end_date = r.get("end_date") or ""
            is_expired = end_date and end_date != "—" and end_date < today_str
            updated_text = r["Updated prediction"]
            bubble_css = bubble_style(r["bubble_type"], r["bubble_intensity"], updated_text)
            with col:
                # Card: fixed min-width via container
                st.markdown(
                    f'<div style="min-width: {CARD_MIN_WIDTH_PX - 16}px; padding: 0.5rem; border: 1px solid #dee2e6; border-radius: 8px; margin-bottom: 0.5rem;">'
                    f'<div style="font-size: 0.95em; color: #6c757d;">{r.get("horizon_label", "")}</div>'
                    f'<div style="font-size: 0.85em; color: #6c757d; margin-bottom: 0.35rem;">{r.get("date_range_short", "")}</div>'
                    f'<div style="font-size: 1.25rem; font-weight: 700; margin-bottom: 0.25rem;">{r.get("Days remaining", "")}</div>'
                    f'<div style="font-size: 0.9em;">{r.get("Initial prediction", "")}</div>'
                    f'<div style="margin: 0.25rem 0;"><span style="{bubble_css}">{updated_text}</span></div>'
                    f'<div style="font-size: 0.95em;">{r.get("Result", "") or "—"}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                # Actions (same behavior as before)
                if confirm_remove_id == row_id:
                    _c1, _c2 = st.columns([1, 1])
                    with _c1:
                        if st.button("Confirm remove", key=f"confirm_rem_{row_id}", type="primary"):
                            delete_tracked_prediction(row_id)
                            _clear_modals()
                            st.session_state.pop("confirm_remove_id", None)
                            st.rerun()
                    with _c2:
                        if st.button("Cancel", key=f"cancel_rem_{row_id}"):
                            _clear_modals()
                            st.session_state.pop("confirm_remove_id", None)
                            st.rerun()
                elif confirm_archive_id == row_id:
                    _c1, _c2 = st.columns([1, 1])
                    with _c1:
                        if st.button("Confirm archive", key=f"confirm_arch_{row_id}", type="primary"):
                            archive_prediction(row_id)
                            _clear_modals()
                            st.session_state.pop("confirm_archive_id", None)
                            st.rerun()
                    with _c2:
                        if st.button("Cancel", key=f"cancel_arch_{row_id}"):
                            _clear_modals()
                            st.session_state.pop("confirm_archive_id", None)
                            st.rerun()
                else:
                    _adv_col, _arch_col, _rem_col = st.columns([1, 1, 1])
                    with _adv_col:
                        if st.button("📊", key=f"view_{row_id}", type="secondary", help="Advanced"):
                            _clear_modals()
                            st.session_state["detail_id"] = row_id
                            st.session_state["detail_symbol"] = sym
                            st.rerun()
                    with _arch_col:
                        if st.button("📦", key=f"archive_{row_id}", type="secondary", help="Archive"):
                            if not is_expired:
                                st.session_state["confirm_archive_id"] = row_id
                            else:
                                archive_prediction(row_id)
                            _clear_modals()
                            st.rerun()
                    with _rem_col:
                        if st.button("🗑️", key=f"remove_{row_id}", type="secondary", help="Remove"):
                            st.session_state["confirm_remove_id"] = row_id
                            _clear_modals()
                            st.rerun()

# ---------------------------------------------------------------------------
# 4. Footer
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
_foot_l, col_foot_center, _foot_r = st.columns([1, 1, 1])
with col_foot_center:
    _log_col, _analytics_col, _refresh_col, _backfill_col = st.columns([1, 1, 1, 1])
    with _log_col:
        if st.button("View Archived", key="open_log", help="View archived predictions"):
            _clear_modals()
            st.session_state["show_log"] = True
            st.rerun()
    with _analytics_col:
        if st.button("Analytics", key="open_analytics", help="View analytics and accuracy"):
            _clear_modals()
            st.session_state["show_analytics"] = True
            st.rerun()
    with _refresh_col:
        if st.button("Refresh", key="refresh_predictions", help="Re-fetch data and recalculate Updated predictions"):
            symbols = list({p["symbol"] for p in predictions})
            with st.spinner("Refreshing data and recalculating…"):
                refresh_data_for_symbols(symbols)
                result = resolve_past_due_predictions()
                if result["unresolvable"]:
                    st.session_state["resolve_message"] = (
                        f"{len(result['unresolvable'])} prediction(s) could not be resolved (insufficient price data)."
                    )
                else:
                    st.session_state.pop("resolve_message", None)
            _clear_modals()
            st.rerun()
    with _backfill_col:
        if st.button("Backfill", key="backfill_predictions", help="Fill in missing snapshot days (no future data)"):
            with st.status("Backfilling missing days…", expanded=True) as status:
                step = st.empty()
                def report(msg: str) -> None:
                    step.write(msg)
                result = backfill_predictions_for_missing_days(status_callback=report)
                status.update(label="Backfill complete", state="complete")
                step.write(f"Added **{result['backfilled']}** snapshot(s).")
                if result.get("errors"):
                    step.caption(f"{len(result['errors'])} day(s) skipped (insufficient data).")
            _clear_modals()
            st.rerun()

# Only one dialog at a time (Streamlit limitation)
if st.session_state.get("show_log"):
    _show_log_modal()
elif st.session_state.get("show_analytics"):
    _show_analytics_modal()
elif detail_symbol:
    detail_id = st.session_state.get("detail_id")
    show_detail(detail_symbol, detail_id)
