INSERT INTO customers (customer_id, customer_name, region, email)
VALUES
    (1, 'Northwind Demo', 'North', 'northwind@example.invalid'),
    (2, 'Southridge Demo', 'South', 'southridge@example.invalid');

INSERT INTO orders (order_id, customer_id, order_date, net_revenue, status)
VALUES
    (101, 1, DATE '2026-01-05', 1250.00, 'completed'),
    (102, 1, DATE '2026-02-02', 1430.25, 'completed'),
    (103, 2, DATE '2026-01-12', 980.50, 'completed');
