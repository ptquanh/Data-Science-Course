-- ==============================================================================
-- COMPANY RELATIONAL MODEL (SQL SERVER / T-SQL)
-- Full Schema: Tables, Primary Keys, Foreign Keys & Constraints
-- ==============================================================================

CREATE DATABASE COMPANY;
GO
USE COMPANY;
GO

-- 1. BẢNG EMPLOYEE (Nhân viên)
CREATE TABLE EMPLOYEE (
    Fname       VARCHAR(15)     NOT NULL,
    Minit       CHAR(1),
    Lname       VARCHAR(15)     NOT NULL,
    Ssn         CHAR(9)         NOT NULL,
    Bdate       DATE,
    Address     VARCHAR(50),
    Sex         CHAR(1),
    Salary      DECIMAL(10, 2),
    Super_ssn   CHAR(9),
    Dno         INT             NOT NULL,
    CONSTRAINT PK_EMPLOYEE PRIMARY KEY (Ssn)
);
GO

-- 2. BẢNG DEPARTMENT (Phòng ban)
CREATE TABLE DEPARTMENT (
    Dname           VARCHAR(25) NOT NULL,
    Dnumber         INT         NOT NULL,
    Mgr_ssn         CHAR(9)     NOT NULL,
    Mgr_start_date  DATE,
    CONSTRAINT PK_DEPARTMENT PRIMARY KEY (Dnumber),
    CONSTRAINT UQ_DEPARTMENT_DNAME UNIQUE (Dname)
);
GO

-- 3. BẢNG DEPT_LOCATIONS (Địa điểm phòng ban)
CREATE TABLE DEPT_LOCATIONS (
    Dnumber     INT         NOT NULL,
    Dlocation   VARCHAR(15) NOT NULL,
    CONSTRAINT PK_DEPT_LOCATIONS PRIMARY KEY (Dnumber, Dlocation)
);
GO

-- 4. BẢNG PROJECT (Đề án / Dự án)
CREATE TABLE PROJECT (
    Pname       VARCHAR(25) NOT NULL,
    Pnumber     INT         NOT NULL,
    Plocation   VARCHAR(15),
    Dnum        INT         NOT NULL,
    CONSTRAINT PK_PROJECT PRIMARY KEY (Pnumber),
    CONSTRAINT UQ_PROJECT_PNAME UNIQUE (Pname)
);
GO

-- 5. BẢNG WORKS_ON (Phân công công việc)
CREATE TABLE WORKS_ON (
    Essn        CHAR(9)         NOT NULL,
    Pno         INT             NOT NULL,
    Hours       DECIMAL(4, 1),
    CONSTRAINT PK_WORKS_ON PRIMARY KEY (Essn, Pno)
);
GO

-- 6. BẢNG DEPENDENT (Thân nhân nhân viên)
CREATE TABLE DEPENDENT (
    Essn            CHAR(9)     NOT NULL,
    Dependent_name  VARCHAR(15) NOT NULL,
    Sex             CHAR(1),
    Bdate           DATE,
    Relationship    VARCHAR(15),
    CONSTRAINT PK_DEPENDENT PRIMARY KEY (Essn, Dependent_name)
);
GO

-- ==============================================================================
-- CÁC RÀNG BUỘC KHÓA NGOẠI (FOREIGN KEY CONSTRAINTS)
-- ==============================================================================

-- Khóa ngoại tự tham chiếu quản lý của EMPLOYEE
ALTER TABLE EMPLOYEE
ADD CONSTRAINT FK_EMPLOYEE_SUPERVISOR
FOREIGN KEY (Super_ssn) REFERENCES EMPLOYEE(Ssn);
GO

-- Khóa ngoại EMPLOYEE -> DEPARTMENT
ALTER TABLE EMPLOYEE
ADD CONSTRAINT FK_EMPLOYEE_DEPARTMENT
FOREIGN KEY (Dno) REFERENCES DEPARTMENT(Dnumber);
GO

-- Khóa ngoại trưởng phòng: DEPARTMENT -> EMPLOYEE
ALTER TABLE DEPARTMENT
ADD CONSTRAINT FK_DEPARTMENT_MGR
FOREIGN KEY (Mgr_ssn) REFERENCES EMPLOYEE(Ssn);
GO

-- Khóa ngoại DEPT_LOCATIONS -> DEPARTMENT
ALTER TABLE DEPT_LOCATIONS
ADD CONSTRAINT FK_DEPT_LOCATIONS_DEPARTMENT
FOREIGN KEY (Dnumber) REFERENCES DEPARTMENT(Dnumber);
GO

-- Khóa ngoại PROJECT -> DEPARTMENT
ALTER TABLE PROJECT
ADD CONSTRAINT FK_PROJECT_DEPARTMENT
FOREIGN KEY (Dnum) REFERENCES DEPARTMENT(Dnumber);
GO

-- Khóa ngoại WORKS_ON -> EMPLOYEE & PROJECT
ALTER TABLE WORKS_ON
ADD CONSTRAINT FK_WORKS_ON_EMPLOYEE
FOREIGN KEY (Essn) REFERENCES EMPLOYEE(Ssn);
GO

ALTER TABLE WORKS_ON
ADD CONSTRAINT FK_WORKS_ON_PROJECT
FOREIGN KEY (Pno) REFERENCES PROJECT(Pnumber);
GO

-- Khóa ngoại DEPENDENT -> EMPLOYEE
ALTER TABLE DEPENDENT
ADD CONSTRAINT FK_DEPENDENT_EMPLOYEE
FOREIGN KEY (Essn) REFERENCES EMPLOYEE(Ssn);
GO
