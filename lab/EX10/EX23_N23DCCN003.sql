-- ==============================================================================
-- ASSIGNMENT: EX23 - SQL QUERIES ON COMPANY DATABASE
-- Student ID: N23DCCN003
-- Database: COMPANY (SQL Server / T-SQL)
-- ==============================================================================

USE COMPANY;
GO

-- ------------------------------------------------------------------------------
-- a. Retrieve the names of all employees in department 5 who work more than 
--    10 hours per week on the ProductX project.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
JOIN WORKS_ON w ON e.Ssn = w.Essn
JOIN PROJECT p ON w.Pno = p.Pnumber
WHERE e.Dno = 5
  AND p.Pname = 'ProductX'
  AND w.Hours > 10;
GO

-- ------------------------------------------------------------------------------
-- b. List the names of all employees who have a dependent with the same first 
--    name as themselves.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
WHERE EXISTS (
    SELECT 1
    FROM DEPENDENT d
    WHERE d.Essn = e.Ssn
      AND d.Dependent_name = e.Fname
);
GO

-- ------------------------------------------------------------------------------
-- c. Find the names of all employees who are directly supervised by 'Franklin Wong'.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
JOIN EMPLOYEE s ON e.Super_ssn = s.Ssn
WHERE s.Fname = 'Franklin'
  AND s.Lname = 'Wong';
GO

-- ------------------------------------------------------------------------------
-- d. For each department whose average employee salary is more than $30,000, 
--    retrieve the department name and the number of employees working for that department.
-- ------------------------------------------------------------------------------
SELECT 
    d.Dname AS Department_Name,
    COUNT(e.Ssn) AS Number_Of_Employees
FROM DEPARTMENT d
JOIN EMPLOYEE e ON d.Dnumber = e.Dno
GROUP BY d.Dnumber, d.Dname
HAVING AVG(e.Salary) > 30000;
GO

-- ------------------------------------------------------------------------------
-- e. Retrieve the names of all employees who work in the department that has 
--    the employee with the highest salary among all employees.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
WHERE e.Dno IN (
    SELECT Dno
    FROM EMPLOYEE
    WHERE Salary = (SELECT MAX(Salary) FROM EMPLOYEE)
);
GO

-- ------------------------------------------------------------------------------
-- f. Retrieve the names of all employees whose supervisor's supervisor 
--    has '888665555' for Ssn.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
JOIN EMPLOYEE s1 ON e.Super_ssn = s1.Ssn
JOIN EMPLOYEE s2 ON s1.Super_ssn = s2.Ssn
WHERE s2.Ssn = '888665555';
GO

-- ------------------------------------------------------------------------------
-- g. Retrieve the names of employees who make at least $10,000 more than 
--    the employee who is paid the least in the company.
-- ------------------------------------------------------------------------------
SELECT 
    e.Fname,
    e.Minit,
    e.Lname
FROM EMPLOYEE e
WHERE e.Salary >= (SELECT MIN(Salary) FROM EMPLOYEE) + 10000;
GO

-- ------------------------------------------------------------------------------
-- h. Retrieve the department name, manager name, and manager salary for every department.
-- ------------------------------------------------------------------------------
SELECT 
    d.Dname AS Department_Name,
    CONCAT(m.Fname, ' ', CASE WHEN m.Minit IS NOT NULL THEN m.Minit + ' ' ELSE '' END, m.Lname) AS Manager_Name,
    m.Salary AS Manager_Salary
FROM DEPARTMENT d
JOIN EMPLOYEE m ON d.Mgr_ssn = m.Ssn;
GO

-- ------------------------------------------------------------------------------
-- i. Retrieve the employee name, supervisor name, and employee salary for each 
--    employee who works in the 'Research' department.
-- ------------------------------------------------------------------------------
SELECT 
    CONCAT(e.Fname, ' ', CASE WHEN e.Minit IS NOT NULL THEN e.Minit + ' ' ELSE '' END, e.Lname) AS Employee_Name,
    CONCAT(s.Fname, ' ', CASE WHEN s.Minit IS NOT NULL THEN s.Minit + ' ' ELSE '' END, s.Lname) AS Supervisor_Name,
    e.Salary AS Employee_Salary
FROM EMPLOYEE e
JOIN DEPARTMENT d ON e.Dno = d.Dnumber
LEFT JOIN EMPLOYEE s ON e.Super_ssn = s.Ssn
WHERE d.Dname = 'Research';
GO

-- ------------------------------------------------------------------------------
-- j. Retrieve the project name, controlling department name, number of employees, 
--    and total hours worked per week on the project for each project.
-- ------------------------------------------------------------------------------
SELECT 
    p.Pname AS Project_Name,
    d.Dname AS Controlling_Dept_Name,
    COUNT(w.Essn) AS Number_Of_Employees,
    COALESCE(SUM(w.Hours), 0) AS Total_Hours_Per_Week
FROM PROJECT p
JOIN DEPARTMENT d ON p.Dnum = d.Dnumber
LEFT JOIN WORKS_ON w ON p.Pnumber = w.Pno
GROUP BY p.Pnumber, p.Pname, d.Dname;
GO

-- ------------------------------------------------------------------------------
-- k. Retrieve the project name, controlling department name, number of employees, 
--    and total hours worked per week on the project for each project with 
--    more than one employee working on it.
-- ------------------------------------------------------------------------------
SELECT 
    p.Pname AS Project_Name,
    d.Dname AS Controlling_Dept_Name,
    COUNT(w.Essn) AS Number_Of_Employees,
    COALESCE(SUM(w.Hours), 0) AS Total_Hours_Per_Week
FROM PROJECT p
JOIN DEPARTMENT d ON p.Dnum = d.Dnumber
JOIN WORKS_ON w ON p.Pnumber = w.Pno
GROUP BY p.Pnumber, p.Pname, d.Dname
HAVING COUNT(w.Essn) > 1;
GO

