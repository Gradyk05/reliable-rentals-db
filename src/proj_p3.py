"""
Reliable Rentals - Project Part 3: Database Implementation
Embedded SQL with Python + SQLite

Group: Mostafa Khedr, Ryan Stevenson, Grady Knox

Running this file:
  1. Creates the full schema (tables, CHECK constraints, foreign keys, triggers)
  2. Inserts sample data (at least 5 tuples per relation)
  3. Prints the contents of every table
  4. Runs the 5 transactions from Part 2 (T1-T5) as embedded SQL queries
  5. Tests the integrity constraints by attempting invalid operations

Usage:  python proj_p3.py
Output: assignment3.db (rebuilt from scratch on every run) + console output
"""

import sqlite3

DB_FILE = "assignment3.db"


# ---------------------------------------------------------------------------
# Helper: print a query result as a formatted table
# ---------------------------------------------------------------------------
def print_table(cursor, title, sql, params=()):
    """Run a SELECT and print the result as an aligned text table."""
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    headers = [d[0] for d in cursor.description]
    str_rows = [["NULL" if v is None else str(v) for v in row] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in str_rows)) if str_rows else len(h)
              for i, h in enumerate(headers)]

    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    print(f"\n{title}")
    print(line)
    print("| " + " | ".join(h.ljust(w) for h, w in zip(headers, widths)) + " |")
    print(line.replace("-", "="))
    for r in str_rows:
        print("| " + " | ".join(v.ljust(w) for v, w in zip(r, widths)) + " |")
    print(line)
    print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")
    return rows


# ===========================================================================
# 1. CONNECT TO DATABASE
# ===========================================================================
db_connect = sqlite3.connect(DB_FILE)

# Enable foreign key enforcement in SQLite (off by default)
db_connect.execute("PRAGMA foreign_keys = ON")

cursor = db_connect.cursor()


# ===========================================================================
# 2. CREATE SCHEMA
# ===========================================================================
schema_sql = """
    DROP TABLE IF EXISTS HireAgreement;
    DROP TABLE IF EXISTS Vehicle;
    DROP TABLE IF EXISTS Staff;
    DROP TABLE IF EXISTS Client;
    DROP TABLE IF EXISTS Outlet;

    CREATE TABLE Outlet (
        outletNumber INTEGER PRIMARY KEY
            CHECK (outletNumber BETWEEN 1 AND 999),
        address VARCHAR(100) NOT NULL,
        phoneNumber VARCHAR(15) NOT NULL,
        faxNumber VARCHAR(15)
    );

    CREATE TABLE Staff (
        staffNumber INTEGER PRIMARY KEY
            CHECK (staffNumber > 0),
        fName VARCHAR(30) NOT NULL,
        lName VARCHAR(30) NOT NULL,
        homeAddress VARCHAR(100) NOT NULL,
        homePhoneNo VARCHAR(15) NOT NULL,
        DOB DATE NOT NULL,
        sex CHAR(1) NOT NULL CHECK (sex IN ('M', 'F')),
        dateJoined DATE NOT NULL,
        jobTitle VARCHAR(30) NOT NULL,
        salary DECIMAL(9,2) NOT NULL CHECK (salary > 0),
        outletNumber INTEGER NOT NULL,

        FOREIGN KEY (outletNumber)
            REFERENCES Outlet(outletNumber)
            ON DELETE NO ACTION
            ON UPDATE CASCADE,

        CHECK (date(DOB) IS NOT NULL),
        CHECK (date(dateJoined) IS NOT NULL),
        CHECK (dateJoined > DOB)
    );

    CREATE TABLE Vehicle (
        registrationNumber VARCHAR(10) PRIMARY KEY
            CHECK (length(registrationNumber) BETWEEN 1 AND 10
                AND registrationNumber NOT GLOB '*[^A-Z0-9 ]*'
            ),
        make VARCHAR(30) NOT NULL,
        model VARCHAR(30) NOT NULL,
        engineSize DECIMAL(3,1) NOT NULL CHECK (engineSize > 0),
        capacity INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 60),
        currentMileage INTEGER NOT NULL CHECK (currentMileage >= 0),
        dailyHireRate DECIMAL(6,2) NOT NULL CHECK (dailyHireRate > 0),
        outletNumber INTEGER NOT NULL,

        FOREIGN KEY (outletNumber) REFERENCES Outlet(outletNumber)
            ON DELETE NO ACTION
            ON UPDATE CASCADE
    );

    CREATE TABLE Client (
        clientNumber INTEGER PRIMARY KEY
            CHECK (clientNumber > 0),
        fName VARCHAR(30) NOT NULL,
        lName VARCHAR(30) NOT NULL,
        homeAddress VARCHAR(100) NOT NULL,
        phoneNumber VARCHAR(15) NOT NULL,
        DOB DATE NOT NULL,
        DLN VARCHAR(20) NOT NULL UNIQUE,

        CHECK (date(DOB) IS NOT NULL),
        CHECK (length(DLN) BETWEEN 1 AND 20)
    );

    CREATE TABLE HireAgreement (
        hireNumber INTEGER PRIMARY KEY
            CHECK (hireNumber > 0),
        startDate DATE NOT NULL,
        terminationDate DATE NOT NULL,
        mileageBefore INTEGER NOT NULL
            CHECK (mileageBefore >= 0),
        mileageAfter INTEGER
            CHECK (
                mileageAfter IS NULL
                OR mileageAfter >= mileageBefore
            ),
        clientNumber INTEGER NOT NULL,
        registrationNumber VARCHAR(10) NOT NULL,

        FOREIGN KEY (clientNumber) REFERENCES Client(clientNumber)
            ON DELETE NO ACTION
            ON UPDATE CASCADE,
        FOREIGN KEY (registrationNumber) REFERENCES Vehicle(registrationNumber)
            ON DELETE NO ACTION
            ON UPDATE CASCADE,

        CHECK (date(startDate) IS NOT NULL),
        CHECK (date(terminationDate) IS NOT NULL),
        CHECK (terminationDate >= startDate)
    );

    -- General constraint 3: starting mileage must equal the vehicle's current mileage
    CREATE TRIGGER check_starting_mileage
    BEFORE INSERT ON HireAgreement
    FOR EACH ROW
    WHEN NEW.mileageBefore != (
        SELECT currentMileage
        FROM Vehicle
        WHERE registrationNumber = NEW.registrationNumber
    )
    BEGIN
        SELECT RAISE(ABORT,
            'Starting mileage must match vehicle current mileage');
    END;

    -- General constraint 3 (second half): when a vehicle is returned,
    -- Vehicle.currentMileage is updated to mileageAfter
    CREATE TRIGGER update_mileage_on_return
    AFTER UPDATE OF mileageAfter ON HireAgreement
    FOR EACH ROW
    WHEN NEW.mileageAfter IS NOT NULL
    BEGIN
        UPDATE Vehicle
        SET currentMileage = NEW.mileageAfter
        WHERE registrationNumber = NEW.registrationNumber;
    END;

    -- Same rule when a completed hire is entered in one step
    CREATE TRIGGER update_mileage_on_insert
    AFTER INSERT ON HireAgreement
    FOR EACH ROW
    WHEN NEW.mileageAfter IS NOT NULL
    BEGIN
        UPDATE Vehicle
        SET currentMileage = NEW.mileageAfter
        WHERE registrationNumber = NEW.registrationNumber;
    END;

    -- General constraint 4: client must be 18+ on the start date
    CREATE TRIGGER check_client_age
    BEFORE INSERT ON HireAgreement
    FOR EACH ROW
    WHEN (
        SELECT date(DOB, '+18 years')
        FROM Client
        WHERE clientNumber = NEW.clientNumber
    ) > NEW.startDate
    BEGIN
        SELECT RAISE(ABORT,
            'Client must be at least 18 years old');
    END;

    -- General constraint 5: no overlapping hires for the same vehicle
    CREATE TRIGGER prevent_double_booking
    BEFORE INSERT ON HireAgreement
    FOR EACH ROW
    WHEN EXISTS (
        SELECT 1
        FROM HireAgreement
        WHERE registrationNumber = NEW.registrationNumber
        AND NOT (
            terminationDate < NEW.startDate
            OR NEW.terminationDate < startDate
        )
    )
    BEGIN
        SELECT RAISE(ABORT,
            'Vehicle already has an overlapping hire agreement');
    END;

    -- Same rule when an existing agreement's dates or vehicle are changed
    CREATE TRIGGER prevent_double_booking_on_update
    BEFORE UPDATE OF startDate, terminationDate, registrationNumber
        ON HireAgreement
    FOR EACH ROW
    WHEN EXISTS (
        SELECT 1
        FROM HireAgreement
        WHERE registrationNumber = NEW.registrationNumber
        AND hireNumber != NEW.hireNumber
        AND NOT (
            terminationDate < NEW.startDate
            OR NEW.terminationDate < startDate
        )
    )
    BEGIN
        SELECT RAISE(ABORT,
            'Vehicle already has an overlapping hire agreement');
    END;

    -- General constraint 7: every outlet keeps at least one staff member
    CREATE TRIGGER keep_one_staff
    BEFORE DELETE ON Staff
    FOR EACH ROW
    WHEN (
        SELECT COUNT(*)
        FROM Staff
        WHERE outletNumber = OLD.outletNumber
    ) <= 1
    BEGIN
        SELECT RAISE(ABORT,
            'Every outlet must have at least one staff member');
    END;

    CREATE TRIGGER keep_one_staff_on_transfer
    BEFORE UPDATE OF outletNumber ON Staff
    FOR EACH ROW
    WHEN NEW.outletNumber != OLD.outletNumber
    AND (
        SELECT COUNT(*)
        FROM Staff
        WHERE outletNumber = OLD.outletNumber
    ) <= 1
    BEGIN
        SELECT RAISE(ABORT,
            'Every outlet must have at least one staff member');
    END;

    -- General constraint 7: every outlet keeps at least one vehicle
    CREATE TRIGGER keep_one_vehicle
    BEFORE DELETE ON Vehicle
    FOR EACH ROW
    WHEN (
        SELECT COUNT(*)
        FROM Vehicle
        WHERE outletNumber = OLD.outletNumber
    ) <= 1
    BEGIN
        SELECT RAISE(ABORT,
            'Every outlet must have at least one vehicle');
    END;

    CREATE TRIGGER keep_one_vehicle_on_transfer
    BEFORE UPDATE OF outletNumber ON Vehicle
    FOR EACH ROW
    WHEN NEW.outletNumber != OLD.outletNumber
    AND (
        SELECT COUNT(*)
        FROM Vehicle
        WHERE outletNumber = OLD.outletNumber
    ) <= 1
    BEGIN
        SELECT RAISE(ABORT,
            'Every outlet must have at least one vehicle');
    END;

    -- General constraint 8: hire agreements are kept for history
    CREATE TRIGGER prevent_hire_deletion
    BEFORE DELETE ON HireAgreement
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT,
            'Hire agreements must be preserved for history');
    END;
"""

# executescript() runs a multi-statement script; execute() only runs one.
cursor.executescript(schema_sql)
n_tables, n_triggers = cursor.execute(
    "SELECT SUM(type = 'table'), SUM(type = 'trigger') FROM sqlite_master"
).fetchone()
print(f"Schema created: {n_tables} tables, {n_triggers} triggers.")


# ===========================================================================
# 3. INSERT SAMPLE DATA (at least 5 tuples per relation)
#    Parents are inserted before children so every foreign key resolves.
# ===========================================================================
outlets = [
    (1, '1320 S Dixie Hwy, Coral Gables, FL 33146', '(305) 555-0101', '(305) 555-0102'),
    (2, '200 E Las Olas Blvd, Fort Lauderdale, FL 33301', '(954) 555-0201', '(954) 555-0202'),
    (3, '8001 International Dr, Orlando, FL 32819', '(407) 555-0301', None),  # no fax line
    (4, '4100 W Kennedy Blvd, Tampa, FL 33609', '(813) 555-0401', '(813) 555-0402'),
    (5, '10 W Bay St, Jacksonville, FL 32202', '(904) 555-0501', None),       # no fax line
]
cursor.executemany("INSERT INTO Outlet VALUES (?, ?, ?, ?)", outlets)

staff = [
    (101, 'Maria',   'Gonzalez', '45 Ponce de Leon Blvd, Coral Gables, FL', '(305) 555-1101', '1985-04-12', 'F', '2015-06-01', 'Outlet Manager',    68000.00, 1),
    (102, 'James',   'Carter',   '880 Biscayne Blvd, Miami, FL',            '(305) 555-1102', '1996-09-30', 'M', '2021-03-15', 'Rental Agent',      41000.00, 1),
    (103, 'Aisha',   'Bello',    '12 SE 3rd Ave, Fort Lauderdale, FL',      '(954) 555-1103', '1990-01-22', 'F', '2018-08-20', 'Outlet Manager',    65000.00, 2),
    (104, 'Daniel',  'Kim',      '300 NE 2nd St, Fort Lauderdale, FL',      '(954) 555-1104', '1999-11-05', 'M', '2023-01-09', 'Rental Agent',      39500.00, 2),
    (105, 'Sofia',   'Reyes',    '7600 Dr Phillips Blvd, Orlando, FL',      '(407) 555-1105', '1988-07-17', 'F', '2016-02-29', 'Outlet Manager',    66500.00, 3),
    (106, 'Marcus',  'Johnson',  '55 W Church St, Orlando, FL',             '(407) 555-1106', '1993-03-08', 'M', '2020-10-12', 'Mechanic',          47000.00, 3),
    (107, 'Emily',   'Nguyen',   '900 N Ashley Dr, Tampa, FL',              '(813) 555-1107', '1987-12-01', 'F', '2014-05-19', 'Outlet Manager',    70000.00, 4),
    (108, 'Kevin',   'Patel',    '1500 W Swann Ave, Tampa, FL',             '(813) 555-1108', '2001-06-25', 'M', '2024-07-01', 'Rental Agent',      38000.00, 4),
    (109, 'Grace',   'Okafor',   '220 Riverside Ave, Jacksonville, FL',     '(904) 555-1109', '1984-02-14', 'F', '2012-09-03', 'Outlet Manager',    72000.00, 5),
    (110, 'Luis',    'Martinez', '1 Independent Dr, Jacksonville, FL',      '(904) 555-1110', '1997-08-19', 'M', '2022-04-25', 'Mechanic',          45500.00, 5),
]
cursor.executemany("INSERT INTO Staff VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", staff)

# currentMileage here is the odometer reading BEFORE any hires below are
# recorded; completed hires update it through the update_mileage triggers.
vehicles = [
    ('FL 1001A', 'Toyota',    'Camry',    2.5,  5, 15200, 55.00, 1),
    ('FL 1002C', 'Honda',     'Civic',    2.0,  5,  8400, 45.00, 1),
    ('FL 2001A', 'Ford',      'Transit',  3.5, 15, 42100, 120.00, 2),
    ('FL 2002B', 'Chevrolet', 'Malibu',   1.5,  5, 23050, 50.00, 2),
    ('FL 3001D', 'Chrysler',  'Pacifica', 3.6,  7, 31000, 85.00, 3),
    ('FL 3002E', 'Nissan',    'Altima',   2.5,  5, 12750, 48.00, 3),
    ('FL 4001E', 'Jeep',      'Wrangler', 3.6,  4, 27500, 95.00, 4),
    ('FL 4002F', 'Hyundai',   'Elantra',  2.0,  5,  5600, 42.00, 4),
    ('FL 5001F', 'Tesla',     'Model 3',  0.1,  5, 18900, 110.00, 5),  # EV: nominal engine size
    ('FL 5002G', 'Kia',       'Sorento',  2.5,  7, 21300, 70.00, 5),
]
cursor.executemany("INSERT INTO Vehicle VALUES (?, ?, ?, ?, ?, ?, ?, ?)", vehicles)

clients = [
    (1, 'Olivia',  'Brown',    '1200 Brickell Ave, Miami, FL',        '(305) 555-2001', '1992-05-14', 'B652418920140'),
    (2, 'Ethan',   'Williams', '450 Alton Rd, Miami Beach, FL',       '(305) 555-2002', '1988-10-03', 'W452731880350'),
    (3, 'Chloe',   'Davis',    '75 SW 8th St, Miami, FL',             '(786) 555-2003', '2000-02-27', 'D120554000870'),
    (4, 'Noah',    'Garcia',   '3100 N Ocean Dr, Hollywood, FL',      '(954) 555-2004', '1975-12-19', 'G620731759190'),
    (5, 'Ava',     'Thompson', '600 Channelside Dr, Tampa, FL',       '(813) 555-2005', '1995-07-08', 'T513862950280'),
    (6, 'Liam',    'Adeyemi',  '18 Coral Way, Coral Gables, FL',      '(305) 555-2006', '2009-03-01', 'A350911090610'),  # under 18
]
cursor.executemany("INSERT INTO Client VALUES (?, ?, ?, ?, ?, ?, ?)", clients)

# Hire agreements, in date order per vehicle. mileageBefore always equals the
# vehicle's current mileage at signing (enforced by check_starting_mileage).
# Hires 7 and 8 are still open, so mileageAfter is NULL (assumption 8).
hires = [
    (1, '2026-11-02', '2026-11-05', 15200, 15620, 1, 'FL 1001A'),
    (2, '2026-11-10', '2026-11-14', 23050, 23480, 2, 'FL 2002B'),
    (3, '2026-11-15', '2026-11-16',  8400,  8530, 3, 'FL 1002C'),
    (4, '2026-11-20', '2026-11-27', 31000, 32150, 1, 'FL 3001D'),
    (5, '2026-11-20', '2026-11-22', 15620, 15890, 4, 'FL 1001A'),  # same car as hire 1
    (6, '2026-12-01', '2026-12-04', 27500, 27910, 5, 'FL 4001E'),
    (7, '2026-12-05', '2026-12-10', 18900, None,  2, 'FL 5001F'),
    (8, '2026-12-06', '2026-12-09',  8530, None,  1, 'FL 1002C'),  # same car as hire 3
]
cursor.executemany("INSERT INTO HireAgreement VALUES (?, ?, ?, ?, ?, ?, ?)", hires)

db_connect.commit()
print("Sample data inserted.")


# ===========================================================================
# 4. SHOW TABLE CONTENTS
# ===========================================================================
print("\n" + "=" * 70)
print("TABLE CONTENTS")
print("=" * 70)

print_table(cursor, "Outlet",        "SELECT * FROM Outlet ORDER BY outletNumber")
print_table(cursor, "Staff",         "SELECT * FROM Staff ORDER BY staffNumber")
print_table(cursor, "Vehicle",       "SELECT * FROM Vehicle ORDER BY registrationNumber")
print_table(cursor, "Client",        "SELECT * FROM Client ORDER BY clientNumber")
print_table(cursor, "HireAgreement", "SELECT * FROM HireAgreement ORDER BY hireNumber")


# ===========================================================================
# 5. THE FIVE TRANSACTIONS FROM PART 2 (embedded SQL with parameters)
# ===========================================================================
print("\n" + "=" * 70)
print("QUERIES (Part 2 transactions T1-T5)")
print("=" * 70)

# --- T1 --------------------------------------------------------------------
# Which vehicles at a given outlet are free to hire on a given day?
t1_outlet, t1_day = 1, '2026-12-07'
print_table(cursor,
    f"T1. Vehicles free to hire at outlet {t1_outlet} on {t1_day}",
    """
    SELECT v.registrationNumber, v.make, v.model, v.capacity, v.dailyHireRate
    FROM Vehicle v
    JOIN Outlet o ON o.outletNumber = v.outletNumber
    WHERE o.outletNumber = ?
      AND NOT EXISTS (
          SELECT 1
          FROM HireAgreement h
          WHERE h.registrationNumber = v.registrationNumber
            AND h.startDate <= ?
            AND h.terminationDate >= ?
      )
    ORDER BY v.registrationNumber
    """,
    (t1_outlet, t1_day, t1_day))

# --- T2 --------------------------------------------------------------------
# List every hire agreement a given client has signed, with the vehicle
# hired and the outlet it came from (newest first).
t2_client = 1
print_table(cursor,
    f"T2. Hire agreements signed by client {t2_client}",
    """
    SELECT h.hireNumber, h.startDate, h.terminationDate,
           v.make, v.model, o.address AS outletAddress
    FROM Client c
    JOIN HireAgreement h ON h.clientNumber = c.clientNumber
    JOIN Vehicle v       ON v.registrationNumber = h.registrationNumber
    JOIN Outlet o        ON o.outletNumber = v.outletNumber
    WHERE c.clientNumber = ?
    ORDER BY h.startDate DESC
    """,
    (t2_client,))

# --- T3 --------------------------------------------------------------------
# For a given hire agreement, produce the charge: client name, vehicle,
# days hired, miles driven and total cost. Both the start and termination
# date count as days (assumption 10).
t3_hire = 4
print_table(cursor,
    f"T3. Charge for hire agreement {t3_hire}",
    """
    SELECT h.hireNumber,
           c.fName || ' ' || c.lName                              AS clientName,
           c.homeAddress,
           v.make || ' ' || v.model                               AS vehicle,
           v.dailyHireRate,
           CAST(julianday(h.terminationDate)
                - julianday(h.startDate) + 1 AS INTEGER)          AS daysHired,
           h.mileageAfter - h.mileageBefore                       AS milesDriven,
           printf('%.2f', (julianday(h.terminationDate)
                - julianday(h.startDate) + 1) * v.dailyHireRate)  AS totalCost
    FROM HireAgreement h
    JOIN Client c  ON c.clientNumber = h.clientNumber
    JOIN Vehicle v ON v.registrationNumber = h.registrationNumber
    WHERE h.hireNumber = ?
    """,
    (t3_hire,))

# --- T4 --------------------------------------------------------------------
# List the staff who work at a given outlet with their job titles and
# salaries, under the outlet's address and phone number.
t4_outlet = 1
print_table(cursor,
    f"T4a. Outlet {t4_outlet} details",
    "SELECT outletNumber, address, phoneNumber FROM Outlet WHERE outletNumber = ?",
    (t4_outlet,))
print_table(cursor,
    f"T4b. Staff at outlet {t4_outlet}",
    """
    SELECT s.staffNumber, s.fName, s.lName, s.jobTitle, s.salary, s.dateJoined
    FROM Staff s
    JOIN Outlet o ON o.outletNumber = s.outletNumber
    WHERE o.outletNumber = ?
    ORDER BY s.lName
    """,
    (t4_outlet,))

# --- T5 --------------------------------------------------------------------
# For each outlet, how many hire agreements started in a given month, and how
# much revenue did they bring in? Hires are counted at the vehicle's current
# outlet (assumption 14).
t5_month = '2026-11'
print_table(cursor,
    f"T5. Hires and revenue by outlet for {t5_month}",
    """
    SELECT o.outletNumber, o.address,
           COUNT(h.hireNumber) AS numberOfHires,
           printf('%.2f', SUM((julianday(h.terminationDate)
                - julianday(h.startDate) + 1) * v.dailyHireRate)) AS totalRevenue
    FROM HireAgreement h
    JOIN Vehicle v ON v.registrationNumber = h.registrationNumber
    JOIN Outlet o  ON o.outletNumber = v.outletNumber
    WHERE strftime('%Y-%m', h.startDate) = ?
    GROUP BY o.outletNumber, o.address
    ORDER BY SUM((julianday(h.terminationDate)
                - julianday(h.startDate) + 1) * v.dailyHireRate) DESC
    """,
    (t5_month,))


# ===========================================================================
# 6. CONSTRAINT TESTS
#    Each statement below breaks one rule and should be rejected.
# ===========================================================================
print("\n" + "=" * 70)
print("CONSTRAINT TESTS (each operation should be REJECTED)")
print("=" * 70)

tests = [
    ("Duplicate primary key (Outlet 1)",
     "INSERT INTO Outlet VALUES (1, 'Dup', '(305) 555-9999', NULL)"),
    ("Foreign key: staff at non-existent outlet 99",
     "INSERT INTO Staff VALUES (199, 'Test', 'User', 'Addr', '(305) 555-0000', "
     "'1990-01-01', 'M', '2020-01-01', 'Agent', 40000, 99)"),
    ("Alternate key: duplicate DLN",
     "INSERT INTO Client VALUES (99, 'Dup', 'DLN', 'Addr', '(305) 555-0000', "
     "'1990-01-01', 'B652418920140')"),
    ("Domain: sex must be 'M' or 'F'",
     "INSERT INTO Staff VALUES (198, 'Test', 'User', 'Addr', '(305) 555-0000', "
     "'1990-01-01', 'X', '2020-01-01', 'Agent', 40000, 1)"),
    ("Domain: lowercase registration number",
     "INSERT INTO Vehicle VALUES ('fl 9999z', 'Ford', 'Focus', 2.0, 5, 0, 40, 1)"),
    ("Domain: capacity over 60",
     "INSERT INTO Vehicle VALUES ('FL 9999Z', 'Bus', 'Coach', 9.0, 80, 0, 300, 1)"),
    ("Staff dateJoined before DOB",
     "INSERT INTO Staff VALUES (197, 'Test', 'User', 'Addr', '(305) 555-0000', "
     "'1990-01-01', 'F', '1980-01-01', 'Agent', 40000, 1)"),
    ("Hire period: terminationDate before startDate",
     "INSERT INTO HireAgreement VALUES (99, '2027-01-10', '2027-01-05', 15890, NULL, 3, 'FL 1001A')"),
    ("Mileage on return: mileageAfter < mileageBefore",
     "UPDATE HireAgreement SET mileageAfter = 100 WHERE hireNumber = 7"),
    ("Starting mileage does not match vehicle",
     "INSERT INTO HireAgreement VALUES (99, '2027-01-10', '2027-01-12', 1, NULL, 3, 'FL 1001A')"),
    ("Client under 18 (client 6)",
     "INSERT INTO HireAgreement VALUES (99, '2027-01-10', '2027-01-12', 15890, NULL, 6, 'FL 1001A')"),
    ("Double booking: FL 5001F already hired 2026-12-05 to 2026-12-10",
     "INSERT INTO HireAgreement VALUES (99, '2026-12-08', '2026-12-12', 18900, NULL, 3, 'FL 5001F')"),
    ("Delete a hire agreement (kept for history)",
     "DELETE FROM HireAgreement WHERE hireNumber = 1"),
    ("Delete a client who has hire agreements",
     "DELETE FROM Client WHERE clientNumber = 1"),
    ("Delete an outlet that still has staff and vehicles",
     "DELETE FROM Outlet WHERE outletNumber = 5"),
    ("Remove an outlet's last staff member",
     "DELETE FROM Staff WHERE staffNumber IN (101, 102)"),
    ("Move an outlet's last vehicle away",
     "UPDATE Vehicle SET outletNumber = 2 WHERE outletNumber = 3"),
]

for i, (label, sql) in enumerate(tests, start=1):
    try:
        cursor.execute(sql)
        db_connect.rollback()
        print(f"{i:>2}. {label}\n    -> ACCEPTED (unexpected!)")
    except sqlite3.Error as e:
        db_connect.rollback()
        print(f"{i:>2}. {label}\n    -> REJECTED: {e}")

# A valid operation for contrast: returning hire 7 updates the vehicle's
# current mileage automatically (update_mileage_on_return trigger).
print("\nValid operation: record the return of hire 7 at 19,450 miles")
cursor.execute("UPDATE HireAgreement SET mileageAfter = 19450 WHERE hireNumber = 7")
print_table(cursor, "FL 5001F after return (currentMileage updated by trigger)",
    "SELECT registrationNumber, make, model, currentMileage FROM Vehicle "
    "WHERE registrationNumber = 'FL 5001F'")
db_connect.rollback()   # undo so the saved database matches the sample data

db_connect.close()
print(f"\nDone. Database saved to {DB_FILE}")
