
import streamlit as st
import pandas as pd
import numpy as np
import joblib
import os

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Cooperative Microgrid System",
    page_icon="⚡",
    layout="wide"
)

st.title("⚡ AI-Driven Cooperative and Resilient Microgrid Energy Management System")

st.markdown(
    "AI Load Forecasting | Intelligent Power Sharing | Battery Management | Adaptive Load Shedding"
)

st.divider()

# ==========================================
# LOAD ADVANCED ML MODEL
# ==========================================

MODEL_FILE = "advanced_microgrid_model.pkl"

model = None

if os.path.exists(MODEL_FILE):
    model = joblib.load(MODEL_FILE)

# ==========================================
# SIDEBAR CONTROLS
# ==========================================

st.sidebar.title("⚙️ Microgrid Control Panel")

names = ["Microgrid A", "Microgrid B", "Microgrid C"]

generation = []
demand = []
battery_soc = []

default_generation = [100, 50, 70]
default_demand = [60, 90, 50]
default_soc = [70, 40, 80]

for i in range(3):

    st.sidebar.subheader(names[i])

    generation.append(
        st.sidebar.slider(
            f"Generation (kW) - MG {chr(65+i)}",
            0, 200, default_generation[i]
        )
    )

    demand.append(
        st.sidebar.slider(
            f"Demand (kW) - MG {chr(65+i)}",
            0, 200, default_demand[i]
        )
    )

    battery_soc.append(
        st.sidebar.slider(
            f"Battery SOC (%) - MG {chr(65+i)}",
            20, 90, default_soc[i]
        )
    )

st.sidebar.divider()

communication = st.sidebar.toggle(
    "Communication Network",
    value=True
)

# ==========================================
# POWER BALANCE
# ==========================================

balance = [
    generation[i] - demand[i]
    for i in range(3)
]

st.header("1. Live Microgrid Monitoring")

cols = st.columns(3)

for i in range(3):

    with cols[i]:

        st.subheader(names[i])

        st.metric("Generation", f"{generation[i]} kW")
        st.metric("Demand", f"{demand[i]} kW")

        st.metric(
            "Power Balance",
            f"{balance[i]} kW"
        )

        st.progress(battery_soc[i] / 100)

        st.caption(f"Battery SOC: {battery_soc[i]}%")

        if balance[i] > 0:
            st.success("SURPLUS")

        elif balance[i] < 0:
            st.error("SHORTAGE")

        else:
            st.info("BALANCED")

# ==========================================
# ADVANCED ML FORECASTING
# ==========================================

st.divider()

st.header("2. AI-Based Multi-Microgrid Load Forecasting")

forecast_df = pd.DataFrame()

if model is not None:

    days = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]

    selected_day = st.selectbox(
        "Select forecasting day",
        range(7),
        format_func=lambda x: days[x]
    )

    forecast_results = []

    for mg_id in range(3):

        base = [60, 90, 50][mg_id]

        future = pd.DataFrame({
            "Hour": np.arange(24),
            "Day": [selected_day] * 24,
            "Microgrid_ID": [mg_id] * 24,
            "Base_Demand": [base] * 24
        })

        predictions = model.predict(future)

        for hour in range(24):

            forecast_results.append({
                "Hour": hour,
                "Microgrid": names[mg_id],
                "Predicted Demand (kW)": round(
                    predictions[hour], 2
                )
            })

    forecast_df = pd.DataFrame(forecast_results)

    for mg in names:

        st.subheader(mg)

        mg_data = forecast_df[
            forecast_df["Microgrid"] == mg
        ]

        st.line_chart(
            mg_data.set_index("Hour")[
                ["Predicted Demand (kW)"]
            ]
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Average Forecast",
            f"{mg_data['Predicted Demand (kW)'].mean():.2f} kW"
        )

        col2.metric(
            "Peak Forecast",
            f"{mg_data['Predicted Demand (kW)'].max():.2f} kW"
        )

else:

    st.error("Advanced ML model not found. Check the model file.")

# ==========================================
# COOPERATIVE POWER SHARING
# ==========================================

st.divider()

st.header("3. Intelligent Cooperative Power Sharing")

surplus = {
    names[i]: float(balance[i])
    for i in range(3) if balance[i] > 0
}

shortage = {
    names[i]: float(-balance[i])
    for i in range(3) if balance[i] < 0
}

sharing_results = []

if communication:

    st.success("Communication Network ACTIVE")

    for receiver in shortage:

        for sender in list(surplus):

            if shortage[receiver] <= 0:
                break

            if surplus[sender] <= 0:
                continue

            sent = min(
                surplus[sender],
                30,
                shortage[receiver] / 0.95
            )

            received = sent * 0.95

            surplus[sender] -= sent
            shortage[receiver] -= received

            sharing_results.append({
                "Power Supplier": sender,
                "Power Receiver": receiver,
                "Power Sent (kW)": round(sent, 2),
                "Power Received (kW)": round(received, 2),
                "Transfer Loss (kW)": round(sent - received, 2)
            })

    if sharing_results:

        st.dataframe(
            pd.DataFrame(sharing_results),
            use_container_width=True
        )

    else:

        st.info("No power transfer required.")

else:

    st.error("Communication failure detected!")

    st.warning(
        "Microgrids are operating independently using local information."
    )

# ==========================================
# BATTERY ENERGY MANAGEMENT
# ==========================================

st.divider()

st.header("4. Smart Battery Energy Management")

battery_results = []

for i in range(3):

    soc = battery_soc[i]
    net = balance[i]

    capacity = 150
    efficiency = 0.95

    if net > 0:

        available_room = capacity * (90 - soc) / 100

        charge = min(
            net,
            30,
            available_room / efficiency
        )

        new_soc = soc + (
            charge * efficiency / capacity
        ) * 100

        action = "Charging"
        power = charge

    elif net < 0:

        available_energy = capacity * (soc - 20) / 100

        discharge = min(
            abs(net),
            30,
            available_energy * efficiency
        )

        new_soc = soc - (
            discharge / efficiency / capacity
        ) * 100

        action = "Discharging"
        power = discharge

    else:

        action = "Idle"
        power = 0
        new_soc = soc

    battery_results.append({
        "Microgrid": names[i],
        "Battery Action": action,
        "Battery Power (kW)": round(power, 2),
        "Initial SOC (%)": soc,
        "Final SOC (%)": round(new_soc, 2)
    })

st.dataframe(
    pd.DataFrame(battery_results),
    use_container_width=True
)

# ==========================================
# PRIORITY-BASED LOAD SHEDDING
# ==========================================

st.divider()

st.header("5. Intelligent Priority-Based Load Shedding")

shedding_results = []

for i in range(3):

    remaining = shortage.get(names[i], 0)

    low_load = demand[i] * 0.25
    medium_load = demand[i] * 0.35

    shed_low = min(remaining, low_load)
    remaining -= shed_low

    shed_medium = min(remaining, medium_load)
    remaining -= shed_medium

    shedding_results.append({
        "Microgrid": names[i],
        "Low Load Shed (kW)": round(shed_low, 2),
        "Medium Load Shed (kW)": round(shed_medium, 2),
        "Remaining Shortage (kW)": round(remaining, 2),
        "Critical Load Status": "Protected"
    })

st.dataframe(
    pd.DataFrame(shedding_results),
    use_container_width=True
)

# ==========================================
# POWER COMPARISON
# ==========================================

st.divider()

st.header("6. Generation and Demand Comparison")

comparison = pd.DataFrame({
    "Microgrid": names,
    "Generation": generation,
    "Demand": demand
})

st.bar_chart(
    comparison.set_index("Microgrid")
)

# ==========================================
# FINAL SYSTEM STATUS
# ==========================================

st.divider()

st.header("7. Overall Energy Management Status")

col1, col2, col3 = st.columns(3)

total_generation = sum(generation)
total_demand = sum(demand)

col1.metric(
    "Total Generation",
    f"{total_generation} kW"
)

col2.metric(
    "Total Demand",
    f"{total_demand} kW"
)

col3.metric(
    "Power Balance",
    f"{total_generation-total_demand} kW"
)

if communication:
    st.success("Cooperative network is operational.")

else:
    st.warning("Independent microgrid operation is active.")

st.info(
    "AI forecasting supports coordinated microgrid energy management."
)

st.caption(
    "Academic Simulation Prototype | Cooperative Microgrid Energy Management"
)
