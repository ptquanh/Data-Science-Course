/*
================================================================================
  Course: Data Science / Database Systems
  Exercise: EX10 - Relational Schema Definition
  Student ID: N23DCCN120
  File: EX10_N23DCCN120_Schema.sql
  Database Engine: Microsoft SQL Server
================================================================================
*/

-- 1. Create and switch to Company database
IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'Company')
BEGIN
    CREATE DATABASE Company;
END
GO

USE Company;
GO

-- 2. Drop existing foreign key constraints and tables if they exist
IF OBJECT_ID('FK_EMPLOYEE_DEPARTMENT', 'F') IS NOT NULL
    ALTER TABLE EMPLOYEE DROP CONSTRAINT FK_EMPLOYEE_DEPARTMENT;

IF OBJECT_ID('FK_EMPLOYEE_SUPERVISOR', 'F') IS NOT NULL
    ALTER TABLE EMPLOYEE DROP CONSTRAINT FK_EMPLOYEE_SUPERVISOR;

IF OBJECT_ID('FK_DEPARTMENT_MGR', 'F') IS NOT NULL
    ALTER TABLE DEPARTMENT DROP CONSTRAINT FK_DEPARTMENT_MGR;

IF OBJECT_ID('DEPENDENT', 'U') IS NOT NULL DROP TABLE DEPENDENT;
IF OBJECT_ID('WORKS_ON', 'U') IS NOT NULL DROP TABLE WORKS_ON;
IF OBJECT_ID('PROJECT', 'U') IS NOT NULL DROP TABLE PROJECT;
IF OBJECT_ID('DEPT_LOCATIONS', 'U') IS NOT NULL DROP TABLE DEPT_LOCATIONS;
IF OBJECT_ID('DEPARTMENT', 'U') IS NOT NULL DROP TABLE DEPARTMENT;
IF OBJECT_ID('EMPLOYEE', 'U') IS NOT NULL DROP TABLE EMPLOYEE;
GO

-- 3. Create EMPLOYEE table
CREATE TABLE EMPLOYEE (
    Fname       VARCHAR(15)     NOT NULL,
    Minit       CHAR(1)         NULL,
    Lname       VARCHAR(15)     NOT NULL,
    Ssn         CHAR(9)         NOT NULL,
    Bdate       DATE            NULL,
    Address     VARCHAR(50)     NULL,
    Sex         CHAR(1)         NULL,
    Salary      DECIMAL(10, 2)  NULL,
    Super_ssn   CHAR(9)         NULL,
    Dno         INT             NOT NULL,
    CONSTRAINT PK_EMPLOYEE PRIMARY KEY (Ssn),
    CONSTRAINT CHK_EMPLOYEE_SEX CHECK (Sex IN ('M', 'F'))
);
GO

-- 4. Create DEPARTMENT table
CREATE TABLE DEPARTMENT (
    Dname           VARCHAR(25) NOT NULL,
    Dnumber         INT         NOT NULL,
    Mgr_ssn         CHAR(9)     NOT NULL,
    Mgr_start_date  DATE        NULL,
    CONSTRAINT PK_DEPARTMENT PRIMARY KEY (Dnumber),
    CONSTRAINT UQ_DEPARTMENT_DNAME UNIQUE (Dname)
);
GO

-- 5. Add circular foreign key constraints between EMPLOYEE and DEPARTMENT
ALTER TABLE EMPLOYEE
    ADD CONSTRAINT FK_EMPLOYEE_DEPARTMENT FOREIGN KEY (Dno) 
        REFERENCES DEPARTMENT(Dnumber);

ALTER TABLE EMPLOYEE
    ADD CONSTRAINT FK_EMPLOYEE_SUPERVISOR FOREIGN KEY (Super_ssn) 
        REFERENCES EMPLOYEE(Ssn);

ALTER TABLE DEPARTMENT
    ADD CONSTRAINT FK_DEPARTMENT_MGR FOREIGN KEY (Mgr_ssn) 
        REFERENCES EMPLOYEE(Ssn);
GO

-- 6. Create DEPT_LOCATIONS table
CREATE TABLE DEPT_LOCATIONS (
    Dnumber     INT         NOT NULL,
    Dlocation   VARCHAR(15) NOT NULL,
    CONSTRAINT PK_DEPT_LOCATIONS PRIMARY KEY (Dnumber, Dlocation),
    CONSTRAINT FK_DEPT_LOCATIONS_DEPARTMENT FOREIGN KEY (Dnumber) 
        REFERENCES DEPARTMENT(Dnumber) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE
);
GO

-- 7. Create PROJECT table
CREATE TABLE PROJECT (
    Pname       VARCHAR(25) NOT NULL,
    Pnumber     INT         NOT NULL,
    Plocation   VARCHAR(15) NULL,
    Dnum        INT         NOT NULL,
    CONSTRAINT PK_PROJECT PRIMARY KEY (Pnumber),
    CONSTRAINT UQ_PROJECT_PNAME UNIQUE (Pname),
    CONSTRAINT FK_PROJECT_DEPARTMENT FOREIGN KEY (Dnum) 
        REFERENCES DEPARTMENT(Dnumber)
);
GO

-- 8. Create WORKS_ON table
CREATE TABLE WORKS_ON (
    Essn    CHAR(9)         NOT NULL,
    Pno     INT             NOT NULL,
    Hours   DECIMAL(4, 1)   NULL,
    CONSTRAINT PK_WORKS_ON PRIMARY KEY (Essn, Pno),
    CONSTRAINT FK_WORKS_ON_EMPLOYEE FOREIGN KEY (Essn) 
        REFERENCES EMPLOYEE(Ssn) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE,
    CONSTRAINT FK_WORKS_ON_PROJECT FOREIGN KEY (Pno) 
        REFERENCES PROJECT(Pnumber) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE
);
GO

-- 9. Create DEPENDENT table
CREATE TABLE DEPENDENT (
    Essn            CHAR(9)     NOT NULL,
    Dependent_name  VARCHAR(15) NOT NULL,
    Sex             CHAR(1)     NULL,
    Bdate           DATE        NULL,
    Relationship    VARCHAR(15) NULL,
    CONSTRAINT PK_DEPENDENT PRIMARY KEY (Essn, Dependent_name),
    CONSTRAINT FK_DEPENDENT_EMPLOYEE FOREIGN KEY (Essn) 
        REFERENCES EMPLOYEE(Ssn) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE,
    CONSTRAINT CHK_DEPENDENT_SEX CHECK (Sex IN ('M', 'F'))
);
GO
