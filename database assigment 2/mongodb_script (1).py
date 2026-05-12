from pymongo import MongoClient, ASCENDING, DESCENDING
import pandas as pd
import numpy as np
from datetime import datetime
import time

 
# CONNECTION & DATABASE SETUP
 

print("="*60)
print("NORTHSTAR LOGISTICS - MONGODB SETUP")
print("="*60)

# Connect to MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["northstar"]

# Drop existing collections to start fresh
db.orders.drop()
db.deliveries.drop()
db.customers.drop()
db.drivers.drop()
db.vehicles.drop()
db.app_events.drop()
db.complaints.drop()

print("Connected to MongoDB and reset collections!")

 
# LOAD AND PREPARE DATA
 

print("\n--- Loading CSV files ---")

# Load all datasets
orders = pd.read_csv("orders.csv")
deliveries = pd.read_csv("deliveries.csv")
customers = pd.read_csv("customers.csv")
drivers = pd.read_csv("drivers.csv")
vehicles = pd.read_csv("vehicles.csv")
app_events = pd.read_csv("app_events.csv")
complaints = pd.read_csv("complaints.csv")

print(f"Loaded: {len(orders)} orders, {len(deliveries)} deliveries, {len(customers)} customers")
print(f"Loaded: {len(drivers)} drivers, {len(vehicles)} vehicles, {len(app_events)} app events, {len(complaints)} complaints")

 
# DATA PREPARATION - CALCULATE DELAY TIMES
 

print("\n--- Calculating delivery delays ---")

# Merge orders and deliveries
df = pd.merge(orders, deliveries, on="order_id", how="left")

# Convert date columns to datetime with error handling
print("Converting date columns...")
df['order_created_at'] = pd.to_datetime(df['order_created_at'], errors='coerce')
df['delivery_completed_at'] = pd.to_datetime(df['delivery_completed_at'], errors='coerce')

# Drop rows where dates are missing (for delay calculation)
df_clean = df.dropna(subset=['order_created_at', 'delivery_completed_at']).copy()

print(f"Records with valid dates: {len(df_clean)} out of {len(df)}")

# Calculate actual delivery time in hours
df_clean['actual_delivery_hours'] = (df_clean['delivery_completed_at'] - df_clean['order_created_at']).dt.total_seconds() / 3600

# Calculate delay_time (actual - promised, minimum 0)
df_clean['delay_time'] = (df_clean['actual_delivery_hours'] - df_clean['promised_window_hours']).clip(lower=0)

# Fill NaN delay_time with 0
df_clean['delay_time'] = df_clean['delay_time'].fillna(0)

# Prepare orders collection data
orders_collection_data = df_clean.to_dict(orient="records")
print(f"Prepared {len(orders_collection_data)} records for insertion")

 
# INSERT DATA INTO MONGODB COLLECTIONS
 

print("\n--- Inserting data into MongoDB collections ---")

# Insert orders with calculated delay
orders_collection = db["orders"]
if orders_collection_data:
    orders_collection.insert_many(orders_collection_data)
    print(f"✓ Inserted {len(orders_collection_data)} documents into 'orders' collection")
else:
    print("⚠ Warning: No data to insert into orders collection")

# Insert other collections
customers_collection = db["customers"]
customers_clean = customers.dropna(subset=['customer_id'])
customers_collection.insert_many(customers_clean.to_dict(orient="records"))
print(f"✓ Inserted {len(customers_clean)} documents into 'customers' collection")

drivers_collection = db["drivers"]
drivers_clean = drivers.dropna(subset=['driver_id'])
drivers_collection.insert_many(drivers_clean.to_dict(orient="records"))
print(f"✓ Inserted {len(drivers_clean)} documents into 'drivers' collection")

vehicles_collection = db["vehicles"]
vehicles_clean = vehicles.dropna(subset=['vehicle_id'])
vehicles_collection.insert_many(vehicles_clean.to_dict(orient="records"))
print(f"✓ Inserted {len(vehicles_clean)} documents into 'vehicles' collection")

# Convert timestamp for app_events with error handling
app_events['event_timestamp'] = pd.to_datetime(app_events['event_timestamp'], errors='coerce')
app_events_clean = app_events.dropna(subset=['event_timestamp'])
app_events_collection = db["app_events"]
app_events_collection.insert_many(app_events_clean.to_dict(orient="records"))
print(f"✓ Inserted {len(app_events_clean)} documents into 'app_events' collection")

# Complaints - convert date
complaints['created_at'] = pd.to_datetime(complaints['created_at'], errors='coerce')
complaints_clean = complaints.dropna(subset=['created_at'])
complaints_collection = db["complaints"]
complaints_collection.insert_many(complaints_clean.to_dict(orient="records"))
print(f"✓ Inserted {len(complaints_clean)} documents into 'complaints' collection")

 
# INDEX CREATION FOR QUERY OPTIMIZATION
 

print("\n--- Creating indexes for query optimization ---")

# Orders collection indexes
orders_collection.create_index("order_id", unique=True)
orders_collection.create_index("driver_id")
orders_collection.create_index("customer_id")
orders_collection.create_index("delivery_status")
orders_collection.create_index("delay_time")
orders_collection.create_index([("driver_id", ASCENDING), ("delay_time", DESCENDING)])
print("✓ Orders collection indexes created")

# Customers collection indexes
customers_collection.create_index("customer_id", unique=True)
customers_collection.create_index("loyalty_score")
customers_collection.create_index("home_zone")
print("✓ Customers collection indexes created")

# Drivers collection indexes
drivers_collection.create_index("driver_id", unique=True)
drivers_collection.create_index("driver_rating")
drivers_collection.create_index("years_experience")
print("✓ Drivers collection indexes created")

# App events collection indexes
app_events_collection.create_index("event_type")
app_events_collection.create_index("customer_id")
app_events_collection.create_index("event_timestamp")
app_events_collection.create_index([("event_type", ASCENDING), ("success_flag", ASCENDING)])
print("✓ App events collection indexes created")

# Complaints collection indexes
complaints_collection.create_index("complaint_type")
complaints_collection.create_index("status")
print("✓ Complaints collection indexes created")

print("✓ All indexes created successfully!")

 
# QUERY OPTIMIZATION DEMONSTRATION
 

print("\n--- Query Optimization Demonstration ---")

# Test query performance
print("\nQuery: Find orders for driver D063")
print("-" * 40)

# With index
start_time = time.time()
result_with_index = list(orders_collection.find({"driver_id": "D063"}))
end_time = time.time()
query_time = (end_time - start_time) * 1000
print(f"Query time with index: {query_time:.4f} ms")
print(f"Found {len(result_with_index)} orders")

# Show query plan if results exist
if result_with_index:
    explain_result = orders_collection.find({"driver_id": "D063"}).explain()
    print(f"Index used: {explain_result.get('queryPlanner', {}).get('winningPlan', {}).get('inputStage', {}).get('indexName', 'N/A')}")

 

print("\n" + "="*60)
print("MONGODB AGGREGATION ANALYTICS")
print("="*60)


doc_count = orders_collection.count_documents({})
if doc_count == 0:
    print("\n⚠ WARNING: No data in orders collection. Skipping aggregations.")
    print("Please check that the data was loaded correctly.")
else:
    print(f"\nProcessing {doc_count} documents...")

    # 1. Driver performance analysis
    print("\n1. DRIVER PERFORMANCE (Top 10 by average delay):")
    pipeline_driver = [
        {
            "$match": {
                "driver_id": {"$ne": None, "$ne": "", "$exists": True}
            }
        },
        {
            "$group": {
                "_id": "$driver_id",
                "avg_delay": {"$avg": "$delay_time"},
                "total_orders": {"$sum": 1},
                "delayed_orders": {
                    "$sum": {"$cond": [{"$gt": ["$delay_time", 0]}, 1, 0]}
                },
                "failed_orders": {
                    "$sum": {"$cond": [{"$eq": ["$delivery_status", "Failed"]}, 1, 0]}
                },
                "avg_rating": {"$avg": "$customer_rating_post_delivery"}
            }
        },
        {
            "$match": {
                "total_orders": {"$gte": 1}
            }
        },
        {
            "$sort": {"avg_delay": -1}
        },
        {
            "$limit": 10
        }
    ]

    results = list(orders_collection.aggregate(pipeline_driver))
    if results:
        for result in results:
            print(f"  Driver {result['_id']}: Avg Delay={result['avg_delay']:.2f}h, "
                  f"Delayed={result['delayed_orders']}/{result['total_orders']}, "
                  f"Rating={result['avg_rating']:.2f}")
    else:
        print("  No driver data found")

    # 2. Service type performance
    print("\n2. SERVICE TYPE PERFORMANCE:")
    pipeline_service = [
        {
            "$group": {
                "_id": "$service_type",
                "avg_delay": {"$avg": "$delay_time"},
                "total_orders": {"$sum": 1},
                "total_value": {"$sum": "$order_value"},
                "avg_rating": {"$avg": "$customer_rating_post_delivery"}
            }
        },
        {
            "$sort": {"avg_delay": -1}
        }
    ]

    for result in orders_collection.aggregate(pipeline_service):
        print(f"  {result['_id']}: Avg Delay={result['avg_delay']:.2f}h, "
              f"Orders={result['total_orders']}, Value=${result['total_value']:.2f}")

    # 3. Zone performance analysis
    print("\n3. PICKUP ZONE PERFORMANCE:")
    pipeline_zone = [
        {
            "$group": {
                "_id": "$pickup_zone",
                "avg_delay": {"$avg": "$delay_time"},
                "total_orders": {"$sum": 1},
                "failed_count": {
                    "$sum": {"$cond": [{"$eq": ["$delivery_status", "Failed"]}, 1, 0]}
                }
            }
        },
        {
            "$addFields": {
                "failure_rate": {"$multiply": [{"$divide": ["$failed_count", "$total_orders"]}, 100]}
            }
        },
        {
            "$sort": {"avg_delay": -1}
        },
        {
            "$limit": 5
        }
    ]

    for result in orders_collection.aggregate(pipeline_zone):
        print(f"  {result['_id']}: Avg Delay={result['avg_delay']:.2f}h, "
              f"Failure Rate={result['failure_rate']:.1f}%")

    # 4. App event success rate analysis
    print("\n4. APP EVENT PERFORMANCE:")
    pipeline_events = [
        {
            "$group": {
                "_id": "$event_type",
                "total_events": {"$sum": 1},
                "successful": {
                    "$sum": {"$cond": [{"$eq": ["$success_flag", 1]}, 1, 0]}
                },
                "avg_latency": {"$avg": "$api_latency_ms"}
            }
        },
        {
            "$addFields": {
                "success_rate": {"$multiply": [{"$divide": ["$successful", "$total_events"]}, 100]}
            }
        },
        {
            "$sort": {"total_events": -1}
        }
    ]

    for result in app_events_collection.aggregate(pipeline_events):
        print(f"  {result['_id']}: {result['total_events']} events, "
              f"Success Rate={result['success_rate']:.1f}%, "
              f"Avg Latency={result['avg_latency']:.0f}ms")

    # 5. Customer complaints analysis
    print("\n5. COMPLAINT ANALYSIS BY TYPE:")
    pipeline_complaints = [
        {
            "$group": {
                "_id": "$complaint_type",
                "total_complaints": {"$sum": 1},
                "avg_resolution_days": {"$avg": "$resolution_days"},
                "total_compensation": {"$sum": "$compensation_amount"}
            }
        },
        {
            "$sort": {"total_complaints": -1}
        }
    ]

    for result in complaints_collection.aggregate(pipeline_complaints):
        print(f"  {result['_id']}: {result['total_complaints']} complaints, "
              f"Avg Resolution={result['avg_resolution_days']:.1f} days")

    # 6. Complex aggregation: Customer 360 View
    print("\n6. TOP CUSTOMER 360 VIEW:")
    pipeline_customer360 = [
        {
            "$group": {
                "_id": "$customer_id",
                "total_orders": {"$sum": 1},
                "total_spent": {"$sum": "$order_value"},
                "avg_delay": {"$avg": "$delay_time"},
                "avg_rating": {"$avg": "$customer_rating_post_delivery"}
            }
        },
        {
            "$match": {
                "total_orders": {"$gte": 3}
            }
        },
        {
            "$sort": {"total_spent": -1}
        },
        {
            "$limit": 10
        }
    ]

    print("Top 10 Customers by Spending:")
    for result in orders_collection.aggregate(pipeline_customer360):
        print(f"  Customer {result['_id']}: {result['total_orders']} orders, "
              f"${result['total_spent']:.2f} spent, "
              f"Avg Delay={result['avg_delay']:.2f}h")

 

print("\n" + "="*60)
print("SAMPLE DATA FROM COLLECTIONS")
print("="*60)

print("\nSample Order (with calculated delay):")
sample_order = orders_collection.find_one()
if sample_order:
    print(f"  Order: {sample_order.get('order_id', 'N/A')}, "
          f"Driver: {sample_order.get('driver_id', 'N/A')}, "
          f"Delay: {sample_order.get('delay_time', 0):.2f} hours, "
          f"Status: {sample_order.get('delivery_status', 'N/A')}")
else:
    print("  No orders found in collection")

print("\nSample App Event:")
sample_event = app_events_collection.find_one()
if sample_event:
    print(f"  Event: {sample_event.get('event_type', 'N/A')}, "
          f"Device: {sample_event.get('device_type', 'N/A')}, "
          f"Success: {sample_event.get('success_flag', 0) == 1}")
else:
    print("  No app events found")

 

print("\n" + "="*60)
print("DATABASE SUMMARY")
print("="*60)

print(f"  Orders Collection: {orders_collection.count_documents({})} documents")
print(f"  Customers Collection: {customers_collection.count_documents({})} documents")
print(f"  Drivers Collection: {drivers_collection.count_documents({})} documents")
print(f"  Vehicles Collection: {vehicles_collection.count_documents({})} documents")
print(f"  App Events Collection: {app_events_collection.count_documents({})} documents")
print(f"  Complaints Collection: {complaints_collection.count_documents({})} documents")

print("\n✓ MongoDB setup complete! All data loaded and indexed.")