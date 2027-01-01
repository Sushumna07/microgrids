import os
import joblib
import numpy as np
import pandas as pd
import streamlit as st

# =========================================================
# PAGE CONFIGURATION
# =========================================================
st.set_page_config(
    page_title="AI Cooperative Microgrid System",
    page_icon="⚡",
    layout="wide"
)

st.title("⚡ AI-Driven Cooperative and Resilient Microgrid Energy Management System")
st.markdown(
    "AI Load Forecasting | Intelligent Power Sharing | Battery Management | "
    "Priority-Based Load Shedding"
)
st.caption("Academic simulation prototype | One-hour operating interval")
st.divider()

# =========================================================
# LOAD ML MODEL
# =========================================================
MODEL_FILE = "advanced_microgrid_model.pkl"
model = None
model_error = None

if os.path.exists(MODEL_FILE):
    try:
        model = joblib.load(MODEL_FILE)
    except Exception as exc:
        model_error = str(exc)
else:
    model_error = f"Model file not found: {MODEL_FILE}"

# =========================================================
# SIDEBAR: SYSTEM SETTINGS
# =========================================================
st.sidebar.title("⚙️ Microgrid Control Panel")

number_of_microgrids = st.sidebar.slider(
    "Number of Microgrids", min_value=2, max_value=10, value=3, step=1
)

st.sidebar.subheader("Battery Settings")
battery_capacity = st.sidebar.number_input(
    "Battery capacity per microgrid (kWh)",
    min_value=10.0, max_value=5000.0, value=150.0, step=10.0
)
minimum_soc = st.sidebar.slider(
    "Minimum reserve SOC (%)", min_value=0, max_value=50, value=20
)
maximum_soc = st.sidebar.slider(
    "Maximum charging SOC (%)", min_value=50, max_value=100, value=90
)
battery_power_limit = st.sidebar.number_input(
    "Maximum battery power (kW)",
    min_value=1.0, max_value=1000.0, value=30.0, step=1.0
)
battery_efficiency = st.sidebar.slider(
    "Battery efficiency (%)", min_value=70, max_value=100, value=95
) / 100.0

st.sidebar.subheader("Power Sharing Settings")
transfer_limit = st.sidebar.number_input(
    "Maximum transfer per connection (kW)",
    min_value=1.0, max_value=1000.0, value=30.0, step=1.0
)
transfer_efficiency = st.sidebar.slider(
    "Power transfer efficiency (%)", min_value=80, max_value=100, value=95
) / 100.0

communication = st.sidebar.toggle("Communication Network", value=True)

st.sidebar.info(
    "All battery energy calculations use a one-hour interval. "
    "SOC is the percentage of stored battery energy."
)

# =========================================================
# MICROGRID INPUTS
# =========================================================
st.header("1. Live Microgrid Monitoring")
st.write("Set generation, demand and battery SOC for each microgrid.")

default_generation = [100, 50, 70]
default_demand = [60, 90, 50]
default_soc = [70, 40, 80]

generation = []
demand = []
battery_soc = []
names = [f"Microgrid {chr(65 + i)}" if i < 26 else f"Microgrid {i+1}"
         for i in range(number_of_microgrids)]

input_cols = st.columns(2)
with input_cols[0]:
    st.subheader("Generation and Demand")
    for i, name in enumerate(names):
        with st.expander(name, expanded=(i < 3)):
            gen_default = default_generation[i] if i < 3 else 60
            dem_default = default_demand[i] if i < 3 else 60
            generation.append(
                st.number_input(
                    f"{name} generation (kW)",
                    min_value=0.0, max_value=2000.0,
                    value=float(gen_default), step=5.0, key=f"gen_{i}"
                )
            )
            demand.append(
                st.number_input(
                    f"{name} demand (kW)",
                    min_value=0.0, max_value=2000.0,
                    value=float(dem_default), step=5.0, key=f"dem_{i}"
                )
            )

with input_cols[1]:
    st.subheader("Battery State of Charge")
    for i, name in enumerate(names):
        with st.expander(f"{name} battery", expanded=(i < 3)):
            soc_default = default_soc[i] if i < 3 else 60
            battery_soc.append(
                st.slider(
                    f"{name} SOC (%)",
                    min_value=0, max_value=100,
                    value=soc_default, key=f"soc_{i}"
                )
            )

balance = [generation[i] - demand[i] for i in range(number_of_microgrids)]

# =========================================================
# ENERGY MANAGEMENT CALCULATION
# =========================================================
# Each operating interval represents one hour.
# Battery energy available above reserve = (SOC - reserve) * capacity.
# Battery charging/discharging is limited by the configured kW limit.
eta_b = battery_efficiency
eta_t = transfer_efficiency

soc_final = [float(x) for x in battery_soc]
battery_discharge = [0.0] * number_of_microgrids
battery_charge = [0.0] * number_of_microgrids
local_shortage = [max(0.0, -x) for x in balance]
remaining_surplus = [max(0.0, x) for x in balance]

# First, each microgrid uses its own battery to reduce its local shortage.
for i in range(number_of_microgrids):
    if local_shortage[i] > 0 and battery_soc[i] > minimum_soc:
        energy_above_reserve = (
            (battery_soc[i] - minimum_soc) / 100.0
        ) * battery_capacity
        max_deliverable_power = min(
            battery_power_limit,
            energy_above_reserve * eta_b
        )
        discharge = min(local_shortage[i], max_deliverable_power)
        battery_discharge[i] += discharge
        local_shortage[i] -= discharge
        energy_taken = discharge / eta_b
        soc_final[i] -= (energy_taken / battery_capacity) * 100.0

# Remaining local shortages may receive power from other microgrids.
sharing_results = []
if communication:
    # Generation surplus is shared first.
    for receiver in range(number_of_microgrids):
        for sender in range(number_of_microgrids):
            if receiver == sender or local_shortage[receiver] <= 1e-9:
                continue
            if remaining_surplus[sender] <= 1e-9:
                continue

            sent = min(
                remaining_surplus[sender],
                transfer_limit,
                local_shortage[receiver] / eta_t
            )
            received = sent * eta_t
            remaining_surplus[sender] -= sent
            local_shortage[receiver] -= received
            sharing_results.append({
                "Power Supplier": names[sender],
                "Power Receiver": names[receiver],
                "Source": "Generation surplus",
                "Power Sent (kW)": round(sent, 2),
                "Power Received (kW)": round(received, 2),
                "Transfer Loss (kW)": round(sent - received, 2)
            })

    # If generation surplus is insufficient, eligible batteries may support
    # other microgrids. Donor battery SOC is reduced accordingly.
    for receiver in range(number_of_microgrids):
        for sender in range(number_of_microgrids):
            if receiver == sender or local_shortage[receiver] <= 1e-9:
                continue
            if soc_final[sender] <= minimum_soc:
                continue

            energy_above_reserve = (
                (soc_final[sender] - minimum_soc) / 100.0
            ) * battery_capacity
            donor_power_left = max(
                0.0, battery_power_limit - battery_discharge[sender]
            )
            donor_available = min(
                donor_power_left, energy_above_reserve * eta_b
            )
            if donor_available <= 1e-9:
                continue

            sent = min(
                donor_available,
                transfer_limit,
                local_shortage[receiver] / eta_t
            )
            received = sent * eta_t
            battery_discharge[sender] += sent
            energy_taken = sent / eta_b
            soc_final[sender] -= (energy_taken / battery_capacity) * 100.0
            local_shortage[receiver] -= received

            sharing_results.append({
                "Power Supplier": names[sender],
                "Power Receiver": names[receiver],
                "Source": "Battery support",
                "Power Sent (kW)": round(sent, 2),
                "Power Received (kW)": round(received, 2),
                "Transfer Loss (kW)": round(sent - received, 2)
            })

# Charge batteries from generation surplus remaining after sharing.
for i in range(number_of_microgrids):
    if remaining_surplus[i] > 1e-9 and soc_final[i] < maximum_soc:
        room_kwh = (
            (maximum_soc - soc_final[i]) / 100.0
        ) * battery_capacity
        max_charge_input = min(
            battery_power_limit, room_kwh / eta_b
        )
        charge = min(remaining_surplus[i], max_charge_input)
        battery_charge[i] = charge
        remaining_surplus[i] -= charge
        soc_final[i] += (charge * eta_b / battery_capacity) * 100.0

# Final unmet shortage after local battery and cooperative support.
unmet_shortage = [max(0.0, x) for x in local_shortage]

# =========================================================
# LIVE MONITORING CARDS
# =========================================================
st.subheader("Microgrid Status")
card_cols = st.columns(min(3, number_of_microgrids))
for i, name in enumerate(names):
    with card_cols[i % len(card_cols)]:
        st.markdown(f"**{name}**")
        st.metric("Generation", f"{generation[i]:.1f} kW")
        st.metric("Demand", f"{demand[i]:.1f} kW")
        st.metric("Initial balance", f"{balance[i]:+.1f} kW")
        st.progress(max(0.0, min(1.0, battery_soc[i] / 100.0)))
        st.caption(f"Initial battery SOC: {battery_soc[i]}%")
        if unmet_shortage[i] > 0.01:
            st.error(f"Unmet shortage: {unmet_shortage[i]:.2f} kW")
        elif balance[i] < 0:
            st.success("Shortage supported")
        elif balance[i] > 0:
            st.info("Surplus available / battery charging")
        else:
            st.success("Balanced")

# =========================================================
# AI LOAD FORECASTING
# =========================================================
st.divider()
st.header("2. AI-Based Multi-Microgrid Load Forecasting")

if model is not None:
    days = ["Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday"]
    selected_day = st.selectbox(
        "Select forecasting day", range(7),
        format_func=lambda x: days[x]
    )

    forecast_results = []
    for i, name in enumerate(names):
        # Original model was trained with Microgrid_ID values 0, 1 and 2.
        # For additional microgrids, reuse one of the three learned demand
        # profiles while using that microgrid's current demand as Base_Demand.
        model_id = i if i < 3 else i % 3
        future = pd.DataFrame({
            "Hour": np.arange(24),
            "Day": [selected_day] * 24,
            "Microgrid_ID": [model_id] * 24,
            "Base_Demand": [float(demand[i])] * 24
        })
        try:
            predictions = model.predict(future)
            for hour, prediction in enumerate(predictions):
                forecast_results.append({
                    "Hour": hour,
                    "Microgrid": name,
                    "Predicted Demand (kW)": max(0.0, round(float(prediction), 2))
                })
        except Exception as exc:
            st.error(f"Forecast failed for {name}: {exc}")

    if forecast_results:
        forecast_df = pd.DataFrame(forecast_results)
        forecast_tabs = st.tabs(names)
        for tab, name in zip(forecast_tabs, names):
            with tab:
                mg_data = forecast_df[forecast_df["Microgrid"] == name]
                st.line_chart(
                    mg_data.set_index("Hour")[["Predicted Demand (kW)"]]
                )
                c1, c2 = st.columns(2)
                c1.metric(
                    "Average forecast",
                    f"{mg_data['Predicted Demand (kW)'].mean():.2f} kW"
                )
                c2.metric(
                    "Peak forecast",
                    f"{mg_data['Predicted Demand (kW)'].max():.2f} kW"
                )
        if number_of_microgrids > 3:
            st.caption(
                "Forecast note: the original ML model was trained on three "
                "microgrid profiles. For microgrids 4–10, the app reuses the "
                "learned profile pattern and supplies each microgrid's current "
                "demand as its base demand. Train with data from all 10 "
                "microgrids for fully distinct learned profiles."
            )
else:
    st.error("Advanced ML model could not be loaded.")
    if model_error:
        st.code(model_error)

# =========================================================
# POWER SHARING
# =========================================================
st.divider()
st.header("3. Intelligent Cooperative Power Sharing")
if communication:
    st.success("Communication network ACTIVE")
    if sharing_results:
        st.dataframe(pd.DataFrame(sharing_results), use_container_width=True)
        total_sent = sum(x["Power Sent (kW)"] for x in sharing_results)
        total_received = sum(x["Power Received (kW)"] for x in sharing_results)
        c1, c2, c3 = st.columns(3)
        c1.metric("Total power sent", f"{total_sent:.2f} kW")
        c2.metric("Total power received", f"{total_received:.2f} kW")
        c3.metric("Transfer losses", f"{total_sent-total_received:.2f} kW")
    else:
        st.info("No cooperative power transfer is required with the current inputs.")
else:
    st.warning(
        "Communication failure: microgrids cannot share power. "
        "Each microgrid uses only its own generation and battery."
    )

# =========================================================
# BATTERY MANAGEMENT
# =========================================================
st.divider()
st.header("4. Smart Battery Energy Management")
battery_rows = []
for i, name in enumerate(names):
    if battery_discharge[i] > 0.01 and battery_charge[i] > 0.01:
        action = "Discharging and charging"
    elif battery_discharge[i] > 0.01:
        action = "Discharging"
    elif battery_charge[i] > 0.01:
        action = "Charging"
    else:
        action = "Idle"

    battery_rows.append({
        "Microgrid": name,
        "Battery action": action,
        "Discharge power (kW)": round(battery_discharge[i], 2),
        "Charge power (kW)": round(battery_charge[i], 2),
        "Initial SOC (%)": battery_soc[i],
        "Final SOC (%)": round(max(0.0, min(100.0, soc_final[i])), 2),
        "SOC change (%)": round(soc_final[i] - battery_soc[i], 2)
    })

st.dataframe(pd.DataFrame(battery_rows), use_container_width=True)
st.caption(
    "Battery support is limited by battery capacity, reserve SOC, "
    "maximum battery power and efficiency."
)

# =========================================================
# PRIORITY-BASED LOAD SHEDDING
# =========================================================
st.divider()
st.header("5. Intelligent Priority-Based Load Shedding")
st.write(
    "Any shortage remaining after local battery support and cooperative "
    "power sharing is managed by shedding low-priority loads first, "
    "then medium-priority loads. Critical loads are protected."
)

shedding_rows = []
for i, name in enumerate(names):
    remaining = unmet_shortage[i]
    low_load = demand[i] * 0.25
    medium_load = demand[i] * 0.35

    shed_low = min(remaining, low_load)
    remaining -= shed_low
    shed_medium = min(remaining, medium_load)
    remaining -= shed_medium

    shedding_rows.append({
        "Microgrid": name,
        "Low-priority load shed (kW)": round(shed_low, 2),
        "Medium-priority load shed (kW)": round(shed_medium, 2),
        "Total load shed (kW)": round(shed_low + shed_medium, 2),
        "Unserved shortage (kW)": round(remaining, 2),
        "Critical load status": "Protected"
    })

st.dataframe(pd.DataFrame(shedding_rows), use_container_width=True)

# =========================================================
# GENERATION / DEMAND COMPARISON
# =========================================================
st.divider()
st.header("6. Generation and Demand Comparison")
comparison = pd.DataFrame({
    "Microgrid": names,
    "Generation (kW)": generation,
    "Demand (kW)": demand
})
st.bar_chart(comparison.set_index("Microgrid"))

# =========================================================
# OVERALL STATUS
# =========================================================
st.divider()
st.header("7. Overall Energy Management Status")

total_generation = sum(generation)
total_demand = sum(demand)
total_battery_discharge = sum(battery_discharge)
total_battery_charge = sum(battery_charge)
total_shed = sum(x["Total load shed (kW)"] for x in shedding_rows)
total_unserved = sum(x["Unserved shortage (kW)"] for x in shedding_rows)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total generation", f"{total_generation:.1f} kW")
c2.metric("Total demand", f"{total_demand:.1f} kW")
c3.metric("Battery discharge", f"{total_battery_discharge:.1f} kW")
c4.metric("Total load shed", f"{total_shed:.1f} kW")

if total_unserved > 0.01:
    st.error(f"System warning: {total_unserved:.2f} kW remains unserved.")
elif total_shed > 0.01:
    st.warning("System is stable after priority-based load shedding.")
else:
    st.success("All demand is supported under the current simulation settings.")

if communication:
    st.success("Cooperative network is operational.")
else:
    st.warning("Independent microgrid operation is active.")

st.info(
    "SOC now participates in the energy-management calculation. "
    "Changing SOC can change battery discharge, cooperative battery support, "
    "final SOC and the amount of load shedding."
)
st.caption(
    "Note: This is an academic simulation. The original forecasting model "
    "was trained on three synthetic microgrid profiles; additional microgrids "
    "reuse those profile patterns until a larger training dataset is provided."
)
