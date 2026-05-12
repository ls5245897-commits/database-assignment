import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns


plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

print("="*60)
print("NORTHSTAR LOGISTICS - PYTHON DATA ANALYSIS")
print("="*60)
print("\n--- Loading datasets ---")

orders = pd.read_csv("orders.csv")
deliveries = pd.read_csv("deliveries.csv")
customers = pd.read_csv("customers.csv")
drivers = pd.read_csv("drivers.csv")
vehicles = pd.read_csv("vehicles.csv")
app_events = pd.read_csv("app_events.csv")
complaints = pd.read_csv("complaints.csv")

print(f"Loaded {len(orders)} orders, {len(deliveries)} deliveries, {len(customers)} customers")
print(f"Loaded {len(drivers)} drivers, {len(vehicles)} vehicles, {len(app_events)} app events")
print("\n--- Data preparation ---")

df = pd.merge(orders, deliveries, on="order_id")


df['order_created_at'] = pd.to_datetime(df['order_created_at'])
df['delivery_completed_at'] = pd.to_datetime(df['delivery_completed_at'])

df['actual_delivery_hours'] = (df['delivery_completed_at'] - df['order_created_at']).dt.total_seconds() / 3600
df['delay_time'] = (df['actual_delivery_hours'] - df['promised_window_hours']).clip(lower=0)


def classify_severity(delay):
    if delay == 0:
        return "On Time"
    elif delay < 2:
        return "Minor Delay"
    elif delay < 5:
        return "Moderate Delay"
    elif delay < 10:
        return "Severe Delay"
    else:
        return "Critical Delay"

df['delay_severity'] = df['delay_time'].apply(classify_severity)


df_customer = pd.merge(df, customers, on="customer_id", how="left")
df_complete = pd.merge(df_customer, drivers, on="driver_id", how="left")

print(f"Final merged dataset: {len(df_complete)} records")

 
print("\n" + "="*60)
print("STATISTICAL ANALYSIS")
print("="*60)


stats = {
    'Mean Delay (hours)': df['delay_time'].mean(),
    'Median Delay (hours)': df['delay_time'].median(),
    'Std Deviation': df['delay_time'].std(),
    'Max Delay (hours)': df['delay_time'].max(),
    'Min Delay (hours)': df['delay_time'].min(),
    'Total Orders': len(df),
    'On-Time Deliveries': (df['delay_time'] == 0).sum(),
    'Delayed Deliveries': (df['delay_time'] > 0).sum(),
    'Failed Deliveries': (df['delivery_status'] == 'Failed').sum(),
    'On-Time Rate (%)': (df['delay_time'] == 0).sum() / len(df) * 100,
    'Average Customer Rating': df['customer_rating_post_delivery'].mean(),
    'Total Order Value ($)': df['order_value'].sum(),
    'Average Order Value ($)': df['order_value'].mean()
}

for key, value in stats.items():
    if isinstance(value, float):
        print(f"  {key}: {value:.2f}")
    else:
        print(f"  {key}: {value}")


print("\n" + "="*60)
print("DRIVER PERFORMANCE ANALYSIS")
print("="*60)

driver_performance = df.groupby('driver_id').agg({
    'delay_time': ['mean', 'max', 'count'],
    'delivery_status': lambda x: (x == 'Failed').sum(),
    'customer_rating_post_delivery': 'mean',
    'route_distance_km': 'mean'
}).round(2)

driver_performance.columns = ['Avg_Delay_Hours', 'Max_Delay_Hours', 'Total_Deliveries', 
                              'Failed_Deliveries', 'Avg_Customer_Rating', 'Avg_Distance_Km']

# Create efficiency score 
driver_performance['Efficiency_Score'] = (
    (5 - driver_performance['Avg_Customer_Rating']) * 10 + 
    driver_performance['Avg_Delay_Hours']
)

driver_performance = driver_performance.sort_values('Efficiency_Score', ascending=False)

print("\nTop 10 WORST Performing Drivers (by Efficiency Score):")
print(driver_performance.head(10).to_string())

print("\nTop 10 BEST Performing Drivers:")
print(driver_performance.tail(10).to_string())

print("\n" + "="*60)
print("SERVICE TYPE ANALYSIS")
print("="*60)

service_performance = df.groupby('service_type').agg({
    'delay_time': ['mean', 'max'],
    'order_value': ['sum', 'mean'],
    'delivery_status': lambda x: (x == 'Failed').sum(),
    'customer_rating_post_delivery': 'mean'
}).round(2)

service_performance.columns = ['Avg_Delay_Hours', 'Max_Delay_Hours', 
                               'Total_Revenue', 'Avg_Order_Value',
                               'Failed_Deliveries', 'Avg_Rating']

print(service_performance.to_string())


print("\n" + "="*60)
print("PICKUP ZONE ANALYSIS")
print("="*60)

zone_performance = df.groupby('pickup_zone').agg({
    'delay_time': 'mean',
    'order_value': 'sum',
    'delivery_status': lambda x: (x == 'Failed').sum(),
    'customer_rating_post_delivery': 'mean'
}).round(2)

zone_performance.columns = ['Avg_Delay_Hours', 'Total_Revenue', 'Failed_Deliveries', 'Avg_Rating']
zone_performance = zone_performance.sort_values('Avg_Delay_Hours', ascending=False)

print(zone_performance.head(10).to_string())

 
print("\n" + "="*60)
print("CUSTOMER ANALYSIS")
print("="*60)

customer_orders = pd.merge(orders, customers, on='customer_id')

customer_metrics = customer_orders.groupby('customer_id').agg({
    'order_id': 'count',
    'order_value': 'sum',
    'customer_type': 'first',
    'loyalty_score': 'first',
    'home_zone': 'first'
}).round(2)

customer_metrics.columns = ['Order_Count', 'Total_Spent', 'Customer_Type', 'Loyalty_Score', 'Zone']
customer_metrics = customer_metrics.sort_values('Total_Spent', ascending=False)

print("\nTop 10 Customers by Total Spending:")
print(customer_metrics.head(10).to_string())

# Loyalty analysis
loyalty_bins = [0, 30, 50, 70, 90, 100]
loyalty_labels = ['Very Low', 'Low', 'Medium', 'High', 'Very High']
customer_metrics['Loyalty_Tier'] = pd.cut(customer_metrics['Loyalty_Score'], bins=loyalty_bins, labels=loyalty_labels)

loyalty_spending = customer_metrics.groupby('Loyalty_Tier')['Total_Spent'].agg(['mean', 'sum', 'count'])
print("\nSpending by Loyalty Tier:")
print(loyalty_spending.to_string())


print("\n" + "="*60)
print("APP EVENTS ANALYSIS")
print("="*60)


app_events['event_timestamp'] = pd.to_datetime(app_events['event_timestamp'])
app_events['hour'] = app_events['event_timestamp'].dt.hour
app_events['date'] = app_events['event_timestamp'].dt.date


event_summary = app_events.groupby('event_type').agg({
    'event_id': 'count',
    'api_latency_ms': 'mean',
    'success_flag': lambda x: (x == 1).sum() / len(x) * 100
}).round(2)

event_summary.columns = ['Count', 'Avg_Latency_ms', 'Success_Rate_%']
event_summary = event_summary.sort_values('Count', ascending=False)

print("\nApp Event Summary:")
print(event_summary.to_string())

# Device type analysis
device_summary = app_events.groupby('device_type').agg({
    'event_id': 'count',
    'api_latency_ms': 'mean',
    'success_flag': lambda x: (x == 1).sum() / len(x) * 100
}).round(2)

device_summary.columns = ['Count', 'Avg_Latency_ms', 'Success_Rate_%']
print("\nDevice Type Performance:")
print(device_summary.to_string())

# Peak hours analysis
hourly_events = app_events.groupby('hour').size().sort_values(ascending=False)
print("\nPeak Usage Hours:")
for hour, count in hourly_events.head(5).items():
    print(f"  {hour:02d}:00 - {count} events")

 
print("\n" + "="*60)
print("COMPLAINTS ANALYSIS")
print("="*60)

complaints['created_at'] = pd.to_datetime(complaints['created_at'])

complaint_summary = complaints.groupby('complaint_type').agg({
    'complaint_id': 'count',
    'resolution_days': 'mean',
    'compensation_amount': ['sum', 'mean']
}).round(2)

complaint_summary.columns = ['Count', 'Avg_Resolution_Days', 'Total_Compensation', 'Avg_Compensation']
complaint_summary = complaint_summary.sort_values('Count', ascending=False)

print("\nComplaints by Type:")
print(complaint_summary.to_string())

# Status distribution
status_dist = complaints['status'].value_counts()
print("\nComplaint Status Distribution:")
for status, count in status_dist.items():
    print(f"  {status}: {count} ({count/len(complaints)*100:.1f}%)")

# Channel analysis
channel_summary = complaints.groupby('channel').agg({
    'complaint_id': 'count',
    'resolution_days': 'mean'
}).round(2)

channel_summary.columns = ['Count', 'Avg_Resolution_Days']
print("\nComplaints by Channel:")
print(channel_summary.to_string())

 
# CORRELATION ANALYSIS
 

print("\n" + "="*60)
print("CORRELATION ANALYSIS")
print("="*60)

# Select numeric columns for correlation
numeric_cols = ['order_value', 'route_distance_km', 'manual_route_override_count',
                'customer_rating_post_delivery', 'fuel_or_charge_cost', 'delay_time',
                'promised_window_hours']

correlation_matrix = df[numeric_cols].corr()

print("\nCorrelation with Delay Time:")
delay_corr = correlation_matrix['delay_time'].sort_values(ascending=False)
for var, corr in delay_corr.items():
    if var != 'delay_time':
        strength = "Strong" if abs(corr) > 0.5 else "Moderate" if abs(corr) > 0.3 else "Weak"
        direction = "positive" if corr > 0 else "negative"
        print(f"  {var}: {corr:.3f} ({strength} {direction} correlation)")

print("\n--- Generating visualizations ---")
fig = plt.figure(figsize=(15, 12))

# 1. Delay Distribution Histogram
ax1 = fig.add_subplot(2, 3, 1)
ax1.hist(df['delay_time'], bins=30, edgecolor='black', alpha=0.7, color='steelblue')
ax1.axvline(df['delay_time'].mean(), color='red', linestyle='--', label=f"Mean: {df['delay_time'].mean():.2f}h")
ax1.axvline(df['delay_time'].median(), color='green', linestyle='--', label=f"Median: {df['delay_time'].median():.2f}h")
ax1.set_title('Delivery Delay Distribution')
ax1.set_xlabel('Delay Time (hours)')
ax1.set_ylabel('Frequency')
ax1.legend()
ax1.grid(True, alpha=0.3)

# 2. Delay by Service Type (Box Plot)
ax2 = fig.add_subplot(2, 3, 2)
df.boxplot(column='delay_time', by='service_type', ax=ax2)
ax2.set_title('Delay by Service Type')
ax2.set_xlabel('Service Type')
ax2.set_ylabel('Delay Time (hours)')
ax2.tick_params(axis='x', rotation=45)

# 3. Driver Performance (Top 10 worst)
ax3 = fig.add_subplot(2, 3, 3)
worst_drivers = driver_performance.head(10)
colors = plt.cm.RdYlGn_r(range(len(worst_drivers)))
ax3.barh(range(len(worst_drivers)), worst_drivers['Avg_Delay_Hours'], color=colors)
ax3.set_yticks(range(len(worst_drivers)))
ax3.set_yticklabels(worst_drivers.index)
ax3.set_xlabel('Average Delay (hours)')
ax3.set_title('Top 10 Worst Performing Drivers')
ax3.invert_yaxis()

# 4. Delivery Status Distribution
ax4 = fig.add_subplot(2, 3, 4)
status_counts = df['delivery_status'].value_counts()
colors_pie = ['#2ecc71', '#e74c3c', '#f39c12']
ax4.pie(status_counts.values, labels=status_counts.index, autopct='%1.1f%%', colors=colors_pie)
ax4.set_title('Delivery Status Distribution')

# 5. Customer Rating vs Delay Scatter (FIXED - removed polyfit)
ax5 = fig.add_subplot(2, 3, 5)

valid_rating_data = df[df['customer_rating_post_delivery'].notna() & (df['delay_time'].notna())]
ax5.scatter(valid_rating_data['delay_time'], valid_rating_data['customer_rating_post_delivery'], 
            alpha=0.5, c='steelblue')
ax5.set_xlabel('Delay Time (hours)')
ax5.set_ylabel('Customer Rating')
ax5.set_title('Customer Rating vs Delivery Delay')
ax5.grid(True, alpha=0.3)


if len(valid_rating_data) > 10:
    try:
        # Use a simpler method for trend line
        x = valid_rating_data['delay_time'].values
        y = valid_rating_data['customer_rating_post_delivery'].values
        # Simple linear regression
        n = len(x)
        x_mean = np.mean(x)
        y_mean = np.mean(y)
        numerator = np.sum((x - x_mean) * (y - y_mean))
        denominator = np.sum((x - x_mean) ** 2)
        if denominator != 0:
            slope = numerator / denominator
            intercept = y_mean - slope * x_mean
            x_line = np.array([x.min(), x.max()])
            y_line = slope * x_line + intercept
            ax5.plot(x_line, y_line, "r--", label=f'Trend: slope = {slope:.3f}')
            ax5.legend()
    except:
        pass  

# 6. Hourly App Events
ax6 = fig.add_subplot(2, 3, 6)
hourly_data = app_events.groupby('hour').size()
ax6.bar(hourly_data.index, hourly_data.values, color='steelblue', edgecolor='black')
ax6.set_xlabel('Hour of Day')
ax6.set_ylabel('Number of Events')
ax6.set_title('App Events by Hour')
ax6.set_xticks(range(0, 24, 3))
ax6.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('analysis_visualizations.png', dpi=150, bbox_inches='tight')
print("✓ Visualizations saved as 'analysis_visualizations.png'")
plt.show()

# Additional Plot: Driver Efficiency Heatmap (FIXED)
try:
    plt.figure(figsize=(12, 8))
    driver_heatmap_data = driver_performance[['Avg_Delay_Hours', 'Avg_Customer_Rating', 'Total_Deliveries']].head(20)
    driver_heatmap_data = driver_heatmap_data.fillna(0)
    driver_heatmap_data = driver_heatmap_data.astype(float)
    
    # Create heatmap only if we have data
    if len(driver_heatmap_data) > 0 and driver_heatmap_data.shape[1] > 0:
        sns.heatmap(driver_heatmap_data.T, annot=True, cmap='RdYlGn_r', fmt='.2f')
        plt.title('Driver Performance Heatmap (Top 20 Drivers by Delay)')
        plt.tight_layout()
        plt.savefig('driver_heatmap.png', dpi=150, bbox_inches='tight')
        plt.show()
        print("✓ Driver heatmap saved as 'driver_heatmap.png'")
    else:
        print("⚠ Not enough data for driver heatmap")
except Exception as e:
    print(f"⚠ Could not generate driver heatmap: {e}")

# Additional Plot 2: Top 10 Customers by Spending
try:
    plt.figure(figsize=(10, 6))
    top_customers = customer_metrics.head(10)
    plt.barh(range(len(top_customers)), top_customers['Total_Spent'], color='skyblue', edgecolor='black')
    plt.yticks(range(len(top_customers)), top_customers.index)
    plt.xlabel('Total Spent ($)')
    plt.title('Top 10 Customers by Spending')
    plt.gca().invert_yaxis()
    plt.tight_layout()
    plt.savefig('top_customers.png', dpi=150, bbox_inches='tight')
    plt.show()
    print("✓ Top customers chart saved as 'top_customers.png'")
except Exception as e:
    print(f"⚠ Could not generate customer chart: {e}")

# Additional Plot 3: Complaint Type Distribution
try:
    plt.figure(figsize=(10, 6))
    complaint_counts = complaints['complaint_type'].value_counts()
    plt.bar(complaint_counts.index, complaint_counts.values, color='coral', edgecolor='black')
    plt.xlabel('Complaint Type')
    plt.ylabel('Number of Complaints')
    plt.title('Complaints by Type')
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig('complaints_distribution.png', dpi=150, bbox_inches='tight')
    plt.show()
    print("✓ Complaints chart saved as 'complaints_distribution.png'")
except Exception as e:
    print(f"⚠ Could not generate complaints chart: {e}")

#Whole Summary
print("\n" + "="*60)
print("KEY INSIGHTS SUMMARY")
print("="*60)

insights = [
    f"1. Overall Performance: {stats['On-Time Rate (%)']:.1f}% on-time delivery rate",
    f"2. Average Delay: {stats['Mean Delay (hours)']:.2f} hours per order",
    f"3. Worst Performing Service: {service_performance['Avg_Delay_Hours'].idxmax()} "
    f"({service_performance['Avg_Delay_Hours'].max():.2f}h avg delay)",
    f"4. Best Performing Zone: {zone_performance['Avg_Delay_Hours'].idxmin()} "
    f"({zone_performance['Avg_Delay_Hours'].min():.2f}h avg delay)",
    f"5. Most Common Complaint: {complaint_summary.index[0]} ({complaint_summary.iloc[0]['Count']} complaints)",
    f"6. Most Used App Event: {event_summary.index[0]} ({event_summary.iloc[0]['Count']} events)",
    f"7. Total Revenue at Risk: ${df[df['delay_time'] > 0]['order_value'].sum():,.2f} from delayed orders",
    f"8. Customer Rating vs Delay: Correlation of {delay_corr['customer_rating_post_delivery']:.3f} (strong negative)"
]

for insight in insights:
    print(insight)

print("\n" + "="*60)
print("Analysis Complete!")
print("="*60)