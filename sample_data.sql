-- Synthetic demonstration data only. Run in a new, dedicated database.
BEGIN;
CREATE SCHEMA IF NOT EXISTS automobile;
CREATE SCHEMA IF NOT EXISTS healthcare;

CREATE TABLE IF NOT EXISTS automobile.dealerships (
    dealership_id integer PRIMARY KEY,
    dealership_name text NOT NULL,
    city text NOT NULL
);
CREATE TABLE IF NOT EXISTS automobile.vehicles (
    vehicle_id integer PRIMARY KEY,
    make text NOT NULL,
    model text NOT NULL,
    model_year integer NOT NULL
);
CREATE TABLE IF NOT EXISTS automobile.sales (
    sale_id integer PRIMARY KEY,
    dealership_id integer NOT NULL REFERENCES automobile.dealerships,
    vehicle_id integer NOT NULL REFERENCES automobile.vehicles,
    sale_date date NOT NULL,
    sale_price numeric(12,2) NOT NULL CHECK (sale_price >= 0)
);
COMMENT ON TABLE automobile.sales IS 'Completed vehicle sales. Revenue is the sum of sale_price in USD.';
COMMENT ON COLUMN automobile.sales.sale_price IS 'Final vehicle sale price in US dollars.';
INSERT INTO automobile.dealerships VALUES
    (1, 'North Motors', 'Seattle'), (2, 'South Auto', 'Portland'), (3, 'West Cars', 'Tacoma')
ON CONFLICT (dealership_id) DO NOTHING;
INSERT INTO automobile.vehicles VALUES
    (1, 'Apex', 'Hatch', 2025), (2, 'Apex', 'SUV', 2025), (3, 'Nova', 'Sedan', 2024)
ON CONFLICT (vehicle_id) DO NOTHING;
INSERT INTO automobile.sales VALUES
    (1, 1, 1, '2025-01-15', 25000), (2, 1, 2, '2025-02-02', 42000),
    (3, 2, 3, '2025-02-12', 28000), (4, 2, 2, '2025-03-01', 39000),
    (5, 2, 1, '2025-03-05', 23000), (6, 3, 3, '2025-03-10', 26000)
ON CONFLICT (sale_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS healthcare.departments (
    department_id integer PRIMARY KEY,
    department_name text NOT NULL
);
CREATE TABLE IF NOT EXISTS healthcare.patients (
    patient_id integer PRIMARY KEY,
    age_band text NOT NULL
);
CREATE TABLE IF NOT EXISTS healthcare.visits (
    visit_id integer PRIMARY KEY,
    patient_id integer NOT NULL REFERENCES healthcare.patients,
    department_id integer NOT NULL REFERENCES healthcare.departments,
    visit_date date NOT NULL,
    visit_type text NOT NULL,
    charge_amount numeric(12,2) NOT NULL CHECK (charge_amount >= 0)
);
COMMENT ON TABLE healthcare.patients IS 'Fictional patients identified only by synthetic IDs and age bands.';
COMMENT ON TABLE healthcare.visits IS 'Fictional healthcare visits and charges in USD.';
COMMENT ON COLUMN healthcare.visits.charge_amount IS 'Amount charged for the visit in US dollars, not payments received.';
INSERT INTO healthcare.departments VALUES
    (1, 'Primary Care'), (2, 'Cardiology'), (3, 'Pediatrics')
ON CONFLICT (department_id) DO NOTHING;
INSERT INTO healthcare.patients VALUES
    (1, '18-39'), (2, '40-64'), (3, '65+'), (4, '0-17')
ON CONFLICT (patient_id) DO NOTHING;
INSERT INTO healthcare.visits VALUES
    (1, 1, 1, '2025-01-10', 'Consultation', 150),
    (2, 2, 2, '2025-01-20', 'Consultation', 350),
    (3, 3, 2, '2025-02-02', 'Follow-up', 220),
    (4, 4, 3, '2025-02-15', 'Consultation', 175),
    (5, 1, 1, '2025-03-01', 'Follow-up', 100)
ON CONFLICT (visit_id) DO NOTHING;
COMMIT;
