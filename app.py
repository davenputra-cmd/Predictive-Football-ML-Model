import streamlit as st
import pandas as pd
import joblib
import plotly.graph_objects as go

from config import DATASET_PATH, MODEL_PATH

# 1. Page Configuration
st.set_page_config(page_title="Football Injury Predictor", layout="wide")
st.title("Premier League Injury Risk Dashboard")
st.markdown("Predictive analytics powered by XGBoost and physiological match load data.")

# 2. Load the Artifacts
@st.cache_data
def load_data():
    return pd.read_csv(DATASET_PATH)

@st.cache_resource
def load_model():
    return joblib.load(MODEL_PATH)

df_raw = load_data()
model = load_model()

# 3. Pre-calculate risks for the entire league
# We grab only the most recent season's data for each player to run the current prediction
latest_data = df_raw.sort_values(by=['Player_Name', 'Season']).groupby('Player_Name').tail(1).copy()

features = [
    'Minutes_Played', 
    'Total_Matches_Played',
    'Avg_Rest_Days',
    'Matches_On_Short_Rest',
    'Days_Injured_Previous_Season'
]

# Run the XGBoost model on all players simultaneously
X_all = latest_data[features]
latest_data['Risk_Probability'] = model.predict_proba(X_all)[:, 1] * 100

# Create a pool of healthy players for the top 10 / top 3 rankings
healthy_players = latest_data[latest_data['Is_Currently_Injured'] == 0]

# 4. Interactive Selection UI (with empty default states)
col1, col2 = st.columns(2)

teams = sorted(latest_data['Team'].unique())
# index=None forces the box to be empty by default
selected_team = col1.selectbox("Select Club", teams, index=None, placeholder="Choose a Club...")

selected_player = None
if selected_team:
    team_players = sorted(latest_data[latest_data['Team'] == selected_team]['Player_Name'].unique())
    selected_player = col2.selectbox("Select Player", team_players, index=None, placeholder="Choose a Player...")
else:
    # Disable the player dropdown until a club is chosen
    col2.selectbox("Select Player", [], index=None, placeholder="Choose a Club first...", disabled=True)

st.divider()

# 5. Dynamic UI Rendering

if not selected_team:
    # STATE 1: Default Empty State
    st.subheader("League-Wide High Risk Watchlist")
    st.markdown("Currently highlighting the top 10 healthy players with the highest predicted injury risk across the league.")
    
    top_10 = healthy_players.sort_values(by='Risk_Probability', ascending=False).head(10)
    
    display_df = top_10[['Player_Name', 'Team', 'Risk_Probability', 'Matches_On_Short_Rest', 'Days_Injured_Previous_Season']].copy()
    display_df['Risk_Probability'] = display_df['Risk_Probability'].apply(lambda x: f"{x:.1f}%")
    display_df.rename(columns={'Matches_On_Short_Rest': 'Short Rest Matches', 'Days_Injured_Previous_Season': 'Prior Injury Days'}, inplace=True)
    
    st.dataframe(display_df, width='stretch', hide_index=True)

elif selected_team and not selected_player:
    # STATE 2: Club Selected, No Player Selected
    st.subheader(f"{selected_team} - Squad Risk Overview")
    st.markdown("Please select a player from the dropdown above to view their detailed physiological profile.")
    
    st.write("### Highest Risk Players in Squad")
    top_3 = healthy_players[healthy_players['Team'] == selected_team].sort_values(by='Risk_Probability', ascending=False).head(3)
    
    display_df = top_3[['Player_Name', 'Risk_Probability', 'Matches_On_Short_Rest']].copy()
    display_df['Risk_Probability'] = display_df['Risk_Probability'].apply(lambda x: f"{x:.1f}%")
    st.dataframe(display_df, width='stretch', hide_index=True)

elif selected_team and selected_player:
    # STATE 3: Full Player Profile
    player_data = latest_data[latest_data['Player_Name'] == selected_player].iloc[0]
    
    if player_data['Is_Currently_Injured'] == 1:
        st.error(f"[REHAB] {selected_player} is currently flagged as INJURED in the medical database. Predictive analytics disabled.")
    else:
        risk = player_data['Risk_Probability']
        
        main_col, side_col = st.columns([2, 1])
        
        with main_col:
            st.subheader(f"{selected_player} - Risk Analysis")
            
            # Replaced the Gauge with a sleek Donut Chart
            colors = ['#2ecc71', '#f1c40f', '#e74c3c']
            if risk < 35: 
                chart_color = colors[0]
            elif risk < 65: 
                chart_color = colors[1]
            else: 
                chart_color = colors[2]
            
            fig = go.Figure(data=[go.Pie(
                labels=['Risk', 'Safe'],
                values=[risk, 100-risk],
                hole=.7,
                marker_colors=[chart_color, '#e0e0e0'],
                textinfo='none'
            )])
            
            fig.update_layout(
                showlegend=False,
                margin=dict(t=20, b=20, l=0, r=0),
                height=250,
                annotations=[dict(text=f"{risk:.1f}%", x=0.5, y=0.5, font_size=40, showarrow=False)]
            )
            
            st.plotly_chart(fig, width='stretch')
            
            st.write("### Physiological Load Profile")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Matches", int(player_data['Total_Matches_Played']))
            m2.metric("Short Rest (<4 days)", int(player_data['Matches_On_Short_Rest']))
            m3.metric("Avg Rest Days", f"{player_data['Avg_Rest_Days']:.1f}")
            m4.metric("Prior Injury Days", int(player_data['Days_Injured_Previous_Season']))
            
        with side_col:
            st.subheader("Top 3 Squad Risks")
            top_3 = healthy_players[healthy_players['Team'] == selected_team].sort_values(by='Risk_Probability', ascending=False).head(3)
            
            # Using simple progress bars for a clean side-panel look
            for _, row in top_3.iterrows():
                st.markdown(f"**{row['Player_Name']}**")
                # Streamlit progress bar requires a float between 0.0 and 1.0
                st.progress(float(row['Risk_Probability']) / 100)
                st.caption(f"Risk: {row['Risk_Probability']:.1f}%")
                st.write("---")
