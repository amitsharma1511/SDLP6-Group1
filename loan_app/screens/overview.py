import altair as alt
import pandas as pd
import streamlit as st

from loan_app import store
from loan_app.common import (PARTNERS, REGIONS, get_model, rupees_short,
                             sample_applications)

BAR, INK, MUTED = "#257de0", "#1d2733", "#56616e"


def live_applications():
    rows = []
    for a in store.list_applications():
        final = a["final"]
        rows.append({
            "amount": a["answers"]["loan_amount_inr"], "purpose": a["answers"]["loan_purpose"],
            "partner": PARTNERS[a["partner"]], "region": REGIONS[a["region"]],
            "outcome": final["decision"] if final else None,
            "overridden": bool(final) and final["decision"] != a["recommendation"],
            "reasons": final["customer_reasons"] if final else []})
    return pd.DataFrame(rows)


def bars(df, label, value, text, tooltip, percent=False):
    """Horizontal bars, one colour, value written at the end of each bar."""
    base = alt.Chart(df).encode(
        y=alt.Y(f"{label}:N", sort=None, title=None,
                axis=alt.Axis(labelLimit=420, labelColor=INK, ticks=False, domain=False)),
        x=alt.X(f"{value}:Q", axis=None,
                scale=alt.Scale(domain=[0, 1.15 if percent else df[value].max() * 1.15])),
        tooltip=tooltip)
    chart = (base.mark_bar(color=BAR, size=18, cornerRadiusEnd=4)
             + base.mark_text(align="left", dx=6, color=INK).encode(text=f"{text}:N"))
    st.altair_chart(chart.properties(height=alt.Step(30)).configure_view(stroke=None),
                    width="stretch")


def approvals_by(decided, column, title):
    st.markdown(f"**Approval rate by {title.lower()}**")
    g = (decided.assign(ok=decided["outcome"] == "approve").groupby(column)["ok"]
         .agg(applications="size", approved="sum").reset_index())
    g["rate"] = g["approved"] / g["applications"]
    g = g.sort_values(["rate", "applications"], ascending=False)
    g[column] = g[column].str[0].str.upper() + g[column].str[1:]
    g["text"] = [f"{r:.0%}  ({a} of {n})" for r, a, n in
                 zip(g["rate"], g["approved"], g["applications"])]
    bars(g, column, "rate", "text", percent=True, tooltip=[
        alt.Tooltip(f"{column}:N", title=title),
        alt.Tooltip("rate:Q", title="Approval rate", format=".0%"),
        alt.Tooltip("approved:Q", title="Approved"),
        alt.Tooltip("applications:Q", title="Decided")])
    if (g["applications"] < 30).any():
        st.caption("Groups with fewer than 30 applications can swing widely by chance.")
    with st.expander("Show as a table"):
        st.dataframe(pd.DataFrame({title: g[column], "Decided": g["applications"],
                                   "Approved": g["approved"],
                                   "Approval rate": g["rate"].map("{:.0%}".format)}),
                     hide_index=True)


def lending(df, is_sample):
    decided = df[df["outcome"].notna()]
    approved = decided[decided["outcome"] == "approve"]
    top = st.columns(3)
    top[0].metric("Applications", f"{len(df):,}")
    top[1].metric("Amount requested", rupees_short(df["amount"].sum()))
    top[2].metric("Amount approved", rupees_short(approved["amount"].sum()))
    low = st.columns(3)
    low[0].metric("Approval rate", f"{len(approved) / len(decided):.0%}" if len(decided) else "-",
                  help="Approved, out of applications with a decision.")
    if is_sample:
        low[1].metric("Not repaid in the past", f"{df['not_repaid'].mean():.0%}",
                      help="Share of all these past applicants who did not repay as agreed, "
                           "before any decision. Far higher than in a normal loan book.")
    else:
        low[1].metric("Override rate", f"{decided['overridden'].mean():.0%}" if len(decided) else "-",
                      help="Decisions where the officer went against the recommendation.")
        low[2].metric("Awaiting decision", f"{len(df) - len(decided):,}")
    if decided.empty:
        st.info("Charts appear once decisions have been recorded.")
        return

    st.divider()
    st.markdown("**Top reasons for declining**")
    reasons = decided["reasons"].explode().dropna()
    if reasons.empty:
        st.caption("No declined applications yet.")
    else:
        r = reasons.value_counts().head(8).rename_axis("reason").reset_index(name="count")
        r["text"] = r["count"].astype(str)
        bars(r, "reason", "count", "text", [alt.Tooltip("reason:N", title="Reason"),
                                            alt.Tooltip("count:Q", title="Applications")])
        st.caption("Each declined application gives up to two reasons.")
        with st.expander("Show as a table"):
            st.dataframe(r[["reason", "count"]].rename(
                columns={"reason": "Reason", "count": "Applications"}), hide_index=True)
    approvals_by(decided, "purpose", "Loan purpose")
    approvals_by(decided, "partner", "Sourcing partner")
    approvals_by(decided, "region", "Region")


def outcome_at(df, limit):
    """Per 100 applicants at this approval limit."""
    ok = df["p_bad"] < limit
    scale = 100 / len(df)
    return {"approved": ok.sum() * scale, "lost": (ok & df["not_repaid"]).sum() * scale,
            "turned_away": (~ok & ~df["not_repaid"]).sum() * scale}


def what_if(df):
    st.markdown("How would a stricter or looser approval limit have worked out for "
                f"{len(df)} past applicants whose outcome is known?")
    today = round(get_model().limit * 100)
    chosen = st.slider("Approval limit (risk in 100)", 5, 60, today, key="limit",
                       help="Applications below this risk are approved.")
    now, new = outcome_at(df, today / 100), outcome_at(df, chosen / 100)
    st.markdown("**For every 100 applicants**")
    cols = st.columns(3)
    for col, key, label, colour in [
            (cols[0], "approved", "Approved", "off"),
            (cols[1], "lost", "Approved but did not repay", "inverse"),
            (cols[2], "turned_away", "Good customers turned away", "inverse")]:
        change = round(new[key]) - round(now[key])
        col.metric(label, f"{new[key]:.0f}",
                   delta=f"{change:+d} vs today" if change else None, delta_color=colour)
    st.caption(f"Today's limit is {today} in 100. It assumes one unpaid loan costs as much as "
               "turning away five good customers. Moving the slider changes nothing in the "
               "live process. About 30 in 100 of these past applicants did not repay, far "
               "more than in a normal loan book, so treat the numbers as a direction, not "
               "a forecast.")


st.title("Lending overview")
live_tab, sample_tab, policy_tab = st.tabs(
    ["Our applications", "Sample data", "Approval limit what-if"])
with live_tab:
    live = live_applications()
    if live.empty:
        st.info("No applications yet. The Sample data tab shows what this view looks like.")
    else:
        lending(live, is_sample=False)
with sample_tab:
    st.caption("Sample data: 289 past applicants, with the recommendation they would get "
               "today. Sourcing partner and region were added at random, so differences "
               "between them mean nothing here.")
    lending(sample_applications(), is_sample=True)
with policy_tab:
    what_if(sample_applications())
