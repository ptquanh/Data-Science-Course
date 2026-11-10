/*
================================================================================
  Course: Data Science / Database Systems
  Exercise: EX10 - Sample Data Insertion
  Student ID: N23DCCN120
  File: EX10_N23DCCN120_Data.sql
  Database Engine: Microsoft SQL Server
================================================================================
*/

USE Company;
GO

-- 1. Temporarily disable foreign key constraints to handle circular references
ALTER TABLE EMPLOYEE NOCHECK CONSTRAINT ALL;
ALTER TABLE DEPARTMENT NOCHECK CONSTRAINT ALL;
ALTER TABLE DEPT_LOCATIONS NOCHECK CONSTRAINT ALL;
ALTER TABLE PROJECT NOCHECK CONSTRAINT ALL;
ALTER TABLE WORKS_ON NOCHECK CONSTRAINT ALL;
ALTER TABLE DEPENDENT NOCHECK CONSTRAINT ALL;
GO

-- 2. Clean existing data (enables running script multiple times without duplicate key errors)
DELETE FROM DEPENDENT;
DELETE FROM WORKS_ON;
DELETE FROM PROJECT;
DELETE FROM DEPT_LOCATIONS;
DELETE FROM DEPARTMENT;
DELETE FROM EMPLOYEE;
GO

-- 3. Insert data into EMPLOYEE
INSERT INTO EMPLOYEE (Fname, Minit, Lname, Ssn, Bdate, Address, Sex, Salary, Super_ssn, Dno)
VALUES
    ('John',     'B', 'Smith',   '123456789', '1965-01-09', '731 Fondren, Houston, TX', 'M', 30000.00, '333445555', 5),
    ('Franklin', 'T', 'Wong',    '333445555', '1955-12-08', '638 Voss, Houston, TX',    'M', 40000.00, '888665555', 5),
    ('Alicia',   'J', 'Zelaya',  '999887777', '1968-01-19', '3321 Castle, Spring, TX',  'F', 25000.00, '987654321', 4),
    ('Jennifer', 'S', 'Wallace', '987654321', '1941-06-20', '291 Berry, Bellaire, TX',  'F', 43000.00, '888665555', 4),
    ('Ramesh',   'K', 'Narayan', '666884444', '1962-09-15', '975 Fire Oak, Humble, TX', 'M', 38000.00, '333445555', 5),
    ('Joyce',    'A', 'English', '453453453', '1972-07-31', '5631 Rice, Houston, TX',   'F', 25000.00, '333445555', 5),
    ('Ahmad',    'V', 'Jabbar',  '987987987', '1969-03-29', '980 Dallas, Houston, TX',  'M', 25000.00, '987654321', 4),
    ('James',    'E', 'Borg',    '888665555', '1937-11-10', '450 Stone, Houston, TX',   'M', 55000.00, NULL,        1);
GO

-- 4. Insert data into DEPARTMENT
INSERT INTO DEPARTMENT (Dname, Dnumber, Mgr_ssn, Mgr_start_date)
VALUES
    ('Research',       5, '333445555', '1988-05-22'),
    ('Administration', 4, '987654321', '1995-01-01'),
    ('Headquarters',   1, '888665555', '1981-06-19');
GO

-- 5. Insert data into DEPT_LOCATIONS
INSERT INTO DEPT_LOCATIONS (Dnumber, Dlocation)
VALUES
    (1, 'Houston'),
    (4, 'Stafford'),
    (5, 'Bellaire'),
    (5, 'Sugarland'),
    (5, 'Houston');
GO

-- 6. Insert data into PROJECT
INSERT INTO PROJECT (Pname, Pnumber, Plocation, Dnum)
VALUES
    ('ProductX',        1,  'Bellaire',  5),
    ('ProductY',        2,  'Sugarland', 5),
    ('ProductZ',        3,  'Houston',   5),
    ('Computerization', 10, 'Stafford',  4),
    ('Reorganization',  20, 'Houston',   1),
    ('Newbenefits',     30, 'Stafford',  4);
GO

-- 7. Insert data into WORKS_ON
INSERT INTO WORKS_ON (Essn, Pno, Hours)
VALUES
    ('123456789', 1,  32.5),
    ('123456789', 2,  7.5),
    ('666884444', 3,  40.0),
    ('453453453', 1,  20.0),
    ('453453453', 2,  20.0),
    ('333445555', 2,  10.0),
    ('333445555', 3,  10.0),
    ('333445555', 10, 10.0),
    ('333445555', 20, 10.0),
    ('999887777', 30, 30.0),
    ('999887777', 10, 10.0),
    ('987987987', 10, 35.0),
    ('987987987', 30, 5.0),
    ('987654321', 30, 20.0),
    ('987654321', 20, 15.0),
    ('888665555', 20, NULL);
GO

-- 8. Insert data into DEPENDENT
INSERT INTO DEPENDENT (Essn, Dependent_name, Sex, Bdate, Relationship)
VALUES
    ('333445555', 'Alice',     'F', '1986-04-05', 'Daughter'),
    ('333445555', 'Theodore',  'M', '1983-10-25', 'Son'),
    ('333445555', 'Joy',       'F', '1958-05-03', 'Spouse'),
    ('987654321', 'Abner',     'M', '1942-02-28', 'Spouse'),
    ('123456789', 'Michael',   'M', '1988-01-04', 'Son'),
    ('123456789', 'Alice',     'F', '1988-12-30', 'Daughter'),
    ('123456789', 'Elizabeth', 'F', '1967-05-05', 'Spouse');
GO

-- 9. Re-enable and validate all constraints
ALTER TABLE EMPLOYEE WITH CHECK CHECK CONSTRAINT ALL;
ALTER TABLE DEPARTMENT WITH CHECK CHECK CONSTRAINT ALL;
ALTER TABLE DEPT_LOCATIONS WITH CHECK CHECK CONSTRAINT ALL;
ALTER TABLE PROJECT WITH CHECK CHECK CONSTRAINT ALL;
ALTER TABLE WORKS_ON WITH CHECK CHECK CONSTRAINT ALL;
ALTER TABLE DEPENDENT WITH CHECK CHECK CONSTRAINT ALL;
GO

-- 10. Verification: Display record counts
SELECT 'EMPLOYEE' AS TableName, COUNT(*) AS TotalRows FROM EMPLOYEE
UNION ALL
SELECT 'DEPARTMENT', COUNT(*) FROM DEPARTMENT
UNION ALL
SELECT 'DEPT_LOCATIONS', COUNT(*) FROM DEPT_LOCATIONS
UNION ALL
SELECT 'PROJECT', COUNT(*) FROM PROJECT
UNION ALL
SELECT 'WORKS_ON', COUNT(*) FROM WORKS_ON
UNION ALL
SELECT 'DEPENDENT', COUNT(*) FROM DEPENDENT;
GO
