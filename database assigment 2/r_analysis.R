
library(DBI)
library(RSQLite)
library(ggplot2)
library(dplyr)
library(tidyr)

       
cat("NORTHSTAR LOGISTICS - R SQL ANALYTICS\n")
cat("\n[1] DATABASE CONNECTION\n")
    
con <- dbConnect(SQLite(), "northstar_analytics.db")
cat("✓ Connected to northstar_analytics.db\n")

cat("\n[2] LOADING DATA\n")
    
orders <- read.csv("orders.csv", stringsAsFactors = FALSE)
deliveries <- read.csv("deliveries.csv", stringsAsFactors = FALSE)
customers <- read.csv("customers.csv", stringsAsFactors = FALSE)
drivers <- read.csv("drivers.csv", stringsAsFactors = FALSE)
app_events <- read.csv("app_events.csv", stringsAsFactors = FALSE)
complaints <- read.csv("complaints.csv", stringsAsFactors = FALSE)

cat(sprintf("✓ Orders: %d records\n", nrow(orders)))
cat(sprintf("✓ Deliveries: %d records\n", nrow(deliveries)))
cat(sprintf("✓ Customers: %d records\n", nrow(customers)))
cat(sprintf("✓ Drivers: %d records\n", nrow(drivers)))
cat(sprintf("✓ App Events: %d records\n", nrow(app_events)))
cat(sprintf("✓ Complaints: %d records\n", nrow(complaints)))
cat("\n[3] DATA PREPARATION\n")
    

df <- merge(orders, deliveries, by = "order_id", all.x = TRUE)

cat("Available columns in merged data:\n")
print(names(df)[1:20])

df$order_created_at <- as.POSIXct(df$order_created_at, format="%Y-%m-%d %H:%M:%S")
df$delivery_completed_at <- as.POSIXct(df$delivery_completed_at, format="%Y-%m-%d %H:%M:%S")
df_clean <- df[!is.na(df$order_created_at) & !is.na(df$delivery_completed_at), ]
df_clean$actual_hours <- as.numeric(difftime(df_clean$delivery_completed_at, 
                                              df_clean$order_created_at, 
                                              units = "hours"))
df_clean$delay_time <- pmax(0, df_clean$actual_hours - df_clean$promised_window_hours)

cat(sprintf("✓ Processed %d records with valid dates\n", nrow(df_clean)))
cat(sprintf("  Mean delay: %.2f hours\n", mean(df_clean$delay_time, na.rm=TRUE)))
cat(sprintf("  Max delay: %.2f hours\n", max(df_clean$delay_time, na.rm=TRUE)))


cat("\n[4] WRITING TO SQLITE DATABASE\n")
    

dbWriteTable(con, "orders_data", orders, overwrite = TRUE)
dbWriteTable(con, "deliveries_data", deliveries, overwrite = TRUE)
dbWriteTable(con, "customers_data", customers, overwrite = TRUE)
dbWriteTable(con, "drivers_data", drivers, overwrite = TRUE)
dbWriteTable(con, "app_events_data", app_events, overwrite = TRUE)
dbWriteTable(con, "complaints_data", complaints, overwrite = TRUE)
dbWriteTable(con, "delivery_metrics", df_clean, overwrite = TRUE)

cat("✓ All tables written to database\n")

cat("\n[5] CREATING INDEXES\n")
    

dbExecute(con, "CREATE INDEX IF NOT EXISTS idx_order_id ON orders_data(order_id)")
dbExecute(con, "CREATE INDEX IF NOT EXISTS idx_driver_id ON deliveries_data(driver_id)")
dbExecute(con, "CREATE INDEX IF NOT EXISTS idx_customer_id ON orders_data(customer_id)")
dbExecute(con, "CREATE INDEX IF NOT EXISTS idx_delay_time ON delivery_metrics(delay_time)")
dbExecute(con, "CREATE INDEX IF NOT EXISTS idx_delivery_status ON delivery_metrics(delivery_status)")

cat("✓ Created indexes on order_id, driver_id, customer_id, delay_time, delivery_status\n")

  
# SQL QUERY 1: Driver Performance Analysis
  

cat("\n[6] SQL QUERY 1: DRIVER PERFORMANCE ANALYSIS\n")
    

query1 <- "
SELECT 
    dm.driver_id,
    COUNT(dm.order_id) as total_deliveries,
    ROUND(AVG(dm.delay_time), 2) as avg_delay_hours,
    ROUND(MAX(dm.delay_time), 2) as max_delay_hours,
    ROUND(AVG(dm.customer_rating_post_delivery), 2) as avg_rating,
    SUM(CASE WHEN dm.delivery_status = 'Failed' THEN 1 ELSE 0 END) as failed_count
FROM delivery_metrics dm
WHERE dm.driver_id IS NOT NULL AND dm.driver_id != ''
GROUP BY dm.driver_id
HAVING total_deliveries >= 3
ORDER BY avg_delay_hours DESC
LIMIT 10;
"

driver_performance <- dbGetQuery(con, query1)

cat("\nTOP 10 WORST PERFORMING DRIVERS:\n")
print(driver_performance)

  
# SQL QUERY 2: Customer Value Analysis
  

cat("\n[7] SQL QUERY 2: CUSTOMER VALUE ANALYSIS\n")
    

query2 <- "
SELECT 
    c.customer_id,
    c.customer_type,
    c.home_zone,
    c.loyalty_score,
    COUNT(o.order_id) as total_orders,
    ROUND(SUM(o.order_value), 2) as total_spent,
    ROUND(AVG(o.order_value), 2) as avg_order_value
FROM customers_data c
LEFT JOIN orders_data o ON c.customer_id = o.customer_id
GROUP BY c.customer_id
HAVING total_orders >= 3
ORDER BY total_spent DESC
LIMIT 10;
"

customer_value <- dbGetQuery(con, query2)

cat("\nTOP 10 CUSTOMERS BY SPENDING:\n")
print(customer_value)

  
# SQL QUERY 3: Service Type Performance
  

cat("\n[8] SQL QUERY 3: SERVICE TYPE ANALYSIS\n")
    

query3 <- "
SELECT 
    service_type,
    COUNT(order_id) as total_orders,
    ROUND(AVG(delay_time), 2) as avg_delay_hours,
    ROUND(MAX(delay_time), 2) as max_delay_hours,
    ROUND(SUM(order_value), 2) as total_revenue,
    ROUND(AVG(customer_rating_post_delivery), 2) as avg_customer_rating,
    ROUND(SUM(CASE WHEN delivery_status = 'OnTime' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as on_time_rate
FROM delivery_metrics
GROUP BY service_type
ORDER BY avg_delay_hours DESC;
"

service_performance <- dbGetQuery(con, query3)

cat("\nSERVICE TYPE PERFORMANCE:\n")
print(service_performance)

  
# SQL QUERY 4: Zone Performance Analysis
  

cat("\n[9] SQL QUERY 4: ZONE PERFORMANCE ANALYSIS\n")
    

query4 <- "
SELECT 
    pickup_zone,
    COUNT(order_id) as total_orders,
    ROUND(AVG(delay_time), 2) as avg_delay_hours,
    ROUND(AVG(order_value), 2) as avg_order_value,
    ROUND(SUM(CASE WHEN delivery_status = 'Failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as failure_rate
FROM delivery_metrics
GROUP BY pickup_zone
HAVING total_orders >= 10
ORDER BY avg_delay_hours DESC
LIMIT 5;
"

zone_performance <- dbGetQuery(con, query4)

cat("\nWORST PERFORMING ZONES:\n")
print(zone_performance)

  
# SQL QUERY 5: Complaint Analysis
  

cat("\n[10] SQL QUERY 5: COMPLAINT ANALYSIS\n")
    

query5 <- "
SELECT 
    complaint_type,
    COUNT(complaint_id) as total_complaints,
    ROUND(AVG(resolution_days), 1) as avg_resolution_days,
    ROUND(SUM(compensation_amount), 2) as total_compensation
FROM complaints_data
GROUP BY complaint_type
ORDER BY total_complaints DESC
LIMIT 5;
"

complaint_analysis <- dbGetQuery(con, query5)

cat("\nTOP COMPLAINT TYPES:\n")
print(complaint_analysis)

  
# SQL QUERY 6: App Event Performance
  

cat("\n[11] SQL QUERY 6: APP EVENT PERFORMANCE\n")
    

query6 <- "
SELECT 
    event_type,
    device_type,
    COUNT(*) as event_count,
    ROUND(AVG(api_latency_ms), 0) as avg_latency_ms,
    ROUND(SUM(CASE WHEN success_flag = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as success_rate
FROM app_events_data
GROUP BY event_type, device_type
HAVING event_count >= 10
ORDER BY event_count DESC
LIMIT 10;
"

event_performance <- dbGetQuery(con, query6)

cat("\nAPP EVENT PERFORMANCE:\n")
print(event_performance)

  
# QUERY OPTIMIZATION DEMONSTRATION
  

cat("\n[12] QUERY OPTIMIZATION DEMONSTRATION\n")
    

# Show EXPLAIN QUERY PLAN
cat("\nEXPLAIN QUERY PLAN - Query with WHERE clause:\n")
explain_result <- dbGetQuery(con, "EXPLAIN QUERY PLAN SELECT * FROM delivery_metrics WHERE driver_id = 'D063'")
print(explain_result)

# Performance comparison
cat("\nPERFORMANCE COMPARISON:\n")

# Time the query
start_time <- Sys.time()
result <- dbGetQuery(con, "SELECT * FROM delivery_metrics WHERE driver_id = 'D063'")
end_time <- Sys.time()

query_time <- as.numeric(difftime(end_time, start_time, units = "secs"))
cat(sprintf("  Query time with index: %.4f seconds\n", query_time))
cat(sprintf("  Found %d records for driver D063\n", nrow(result)))

  
# STATISTICAL ANALYSIS IN R
  

cat("\n[13] STATISTICAL ANALYSIS IN R\n")
    

# Basic statistics
stats <- data.frame(
  Metric = c("Mean Delay (hours)", "Median Delay (hours)", "SD Delay", 
             "Max Delay", "Min Delay", "On-Time Rate", "Failed Rate", "Avg Customer Rating"),
  Value = c(
    round(mean(df_clean$delay_time, na.rm=TRUE), 2),
    round(median(df_clean$delay_time, na.rm=TRUE), 2),
    round(sd(df_clean$delay_time, na.rm=TRUE), 2),
    round(max(df_clean$delay_time, na.rm=TRUE), 2),
    round(min(df_clean$delay_time, na.rm=TRUE), 2),
    round(sum(df_clean$delay_time == 0, na.rm=TRUE) / nrow(df_clean) * 100, 1),
    round(sum(df_clean$delivery_status == "Failed", na.rm=TRUE) / nrow(df_clean) * 100, 1),
    round(mean(df_clean$customer_rating_post_delivery, na.rm=TRUE), 2)
  )
)

print(stats)

  
# VISUALIZATIONS
  

cat("\n[14] GENERATING VISUALIZATIONS\n")
    

# Plot 1: Delay Distribution Histogram
p1 <- ggplot(df_clean, aes(x = delay_time)) +
  geom_histogram(bins = 30, fill = "steelblue", color = "black", alpha = 0.7) +
  geom_vline(xintercept = mean(df_clean$delay_time, na.rm=TRUE), 
             color = "red", linetype = "dashed", size = 1) +
  geom_vline(xintercept = median(df_clean$delay_time, na.rm=TRUE), 
             color = "green", linetype = "dashed", size = 1) +
  labs(title = "Delivery Delay Distribution",
       subtitle = paste("Mean:", round(mean(df_clean$delay_time, na.rm=TRUE), 2), 
                       "hours | Median:", round(median(df_clean$delay_time, na.rm=TRUE), 2), "hours"),
       x = "Delay Time (hours)",
       y = "Frequency") +
  theme_minimal()

ggsave("r_delay_distribution.png", p1, width = 10, height = 6)
cat("✓ Saved: r_delay_distribution.png\n")

# Plot 2: Delay by Service Type
p2 <- ggplot(df_clean, aes(x = service_type, y = delay_time, fill = service_type)) +
  geom_boxplot() +
  labs(title = "Delay Distribution by Service Type",
       x = "Service Type",
       y = "Delay Time (hours)") +
  theme_minimal() +
  theme(legend.position = "none") +
  coord_flip()

ggsave("r_delay_by_service.png", p2, width = 10, height = 6)
cat("✓ Saved: r_delay_by_service.png\n")

# Plot 3: Customer Rating vs Delay
p3 <- ggplot(df_clean, aes(x = delay_time, y = customer_rating_post_delivery)) +
  geom_point(alpha = 0.5, color = "steelblue") +
  geom_smooth(method = "lm", se = TRUE, color = "red", na.rm = TRUE) +
  labs(title = "Customer Rating vs Delivery Delay",
       x = "Delay Time (hours)",
       y = "Customer Rating (1-5)") +
  theme_minimal()

ggsave("r_rating_vs_delay.png", p3, width = 10, height = 6)
cat("✓ Saved: r_rating_vs_delay.png\n")

# Plot 4: Delivery Status Pie Chart
status_counts <- table(df_clean$delivery_status)
status_df <- as.data.frame(status_counts)
names(status_df) <- c("Status", "Count")

p4 <- ggplot(status_df, aes(x = "", y = Count, fill = Status)) +
  geom_bar(stat = "identity", width = 1) +
  coord_polar("y", start = 0) +
  geom_text(aes(label = paste0(round(Count/sum(Count)*100, 1), "%")), 
            position = position_stack(vjust = 0.5)) +
  labs(title = "Delivery Status Distribution") +
  theme_void()

ggsave("r_delivery_status.png", p4, width = 8, height = 8)
cat("✓ Saved: r_delivery_status.png\n")

# Plot 5: Top Drivers Bar Chart
if (nrow(driver_performance) > 0) {
  p5 <- ggplot(driver_performance, aes(x = reorder(driver_id, -avg_delay_hours), 
                                        y = avg_delay_hours, fill = avg_delay_hours)) +
    geom_bar(stat = "identity") +
    scale_fill_gradient(low = "yellow", high = "red") +
    labs(title = "Top 10 Drivers with Highest Average Delay",
         x = "Driver ID",
         y = "Average Delay (hours)") +
    theme_minimal() +
    theme(axis.text.x = element_text(angle = 45, hjust = 1))
  
  ggsave("r_top_drivers.png", p5, width = 12, height = 6)
  cat("✓ Saved: r_top_drivers.png\n")
}

# Plot 6: Hourly Delay Pattern
df_clean$hour <- as.POSIXlt(df_clean$order_created_at)$hour
hourly_delay <- aggregate(delay_time ~ hour, data = df_clean, mean)

p6 <- ggplot(hourly_delay, aes(x = hour, y = delay_time)) +
  geom_bar(stat = "identity", fill = "steelblue") +
  labs(title = "Average Delay by Hour of Day",
       x = "Hour (0-23)", y = "Average Delay (hours)") +
  theme_minimal()

ggsave("r_hourly_delay.png", p6, width = 10, height = 6)
cat("✓ Saved: r_hourly_delay.png\n")

  
# CLOSE DATABASE CONNECTION
  

cat("\n[15] CLEANUP\n")
    

dbDisconnect(con)
cat("✓ Database connection closed\n")

  
# FINAL SUMMARY
  

cat("\n============================================================\n")
cat("R SQL ANALYTICS COMPLETE\n")
       
cat("\nGenerated Files:\n")
cat("  - northstar_analytics.db (SQLite database)\n")
cat("  - r_delay_distribution.png\n")
cat("  - r_delay_by_service.png\n")
cat("  - r_rating_vs_delay.png\n")
cat("  - r_delivery_status.png\n")
cat("  - r_top_drivers.png\n")