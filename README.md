# Reliable Rentals – Relational Database Project

Group project for a relational database course: the full design and implementation of a database for **Reliable Rentals**, a company that rents vehicles from several outlets.

**Group:** Mostafa Khedr, Ryan Stevenson, Grady Knox

## Case study

Reliable Rentals rents vehicles from outlets (sites), each with a number, address, phone number and fax number. Every outlet holds a stock of vehicles, identified by registration number, and employs staff. Clients hire vehicles under hire agreements, each identified by a hire number, which record the client, the vehicle, the hire period and the mileage before and after.

## Project parts

| Part | Topic | Deliverable |
| --- | --- | --- |
| 1 | Conceptual design | ER model, entities, relationships, assumptions – `docs/Part1_Conceptual_Design.pdf` |
| 2 | Logical design | Relations, 3NF normalization, five user transactions, integrity constraints, logical ER diagram – `docs/Part2_Logical_Design.pdf` |
| 3 | Implementation | SQLite database built with embedded SQL in Python – `src/proj_p3.py`, `docs/Part3_Implementation.pdf` |

## Database schema

```
Outlet        (outletNumber, address, phoneNumber, faxNumber)
Staff         (staffNumber, fName, lName, homeAddress, homePhoneNo, DOB, sex,
               dateJoined, jobTitle, salary, outletNumber → Outlet)
Vehicle       (registrationNumber, make, model, engineSize, capacity,
               currentMileage, dailyHireRate, outletNumber → Outlet)
Client        (clientNumber, fName, lName, homeAddress, phoneNumber, DOB, DLN [unique])
HireAgreement (hireNumber, startDate, terminationDate, mileageBefore, mileageAfter,
               clientNumber → Client, registrationNumber → Vehicle)
```

Constraints are enforced in the database with primary keys, foreign keys (`ON DELETE NO ACTION`, `ON UPDATE CASCADE`), `UNIQUE`, `NOT NULL`, `CHECK` constraints and 11 triggers (starting mileage, odometer update on return, client age 18+, no double booking, at least one staff member and vehicle per outlet, hire agreements kept for history).

## Running the code

Requires Python 3 only (`sqlite3` is in the standard library).

```bash
cd src
python proj_p3.py
```

The script:

1. Creates the schema in `assignment3.db` (rebuilt from scratch on every run)
2. Inserts sample data – 5 outlets, 10 staff, 10 vehicles, 6 clients, 8 hire agreements
3. Prints the contents of every table
4. Runs the five Part 2 transactions as parameterised queries:
   - **T1** – vehicles free to hire at an outlet on a given day
   - **T2** – all hire agreements signed by a client, with vehicle and outlet
   - **T3** – the charge for a hire agreement (days × daily rate)
   - **T4** – staff at an outlet, under the outlet's details
   - **T5** – number of hires and revenue per outlet for a given month
5. Attempts 17 invalid operations to show each constraint rejecting them

The full console output is in `output/run_output.txt`; screenshots of each table and query are in `screenshots/`.

## Repository structure

```
├── README.md
├── src/proj_p3.py        schema, data, queries, constraint tests
├── docs/                 reports for Parts 1, 2 and 3
├── screenshots/          table contents, query results, constraint tests
└── output/run_output.txt full console output
```
