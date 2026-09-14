# LAB: DATA COLLECTION AND DATA CLEANING

## Adult Census Income Dataset

### 1. Lab Overview

In this lab, you will work with the **Adult Census Income Dataset** from the UCI Machine Learning Repository.

The lab focuses on two fundamental stages of the data preprocessing process:

1. **Data Collection** — obtaining, loading, and understanding data from an external source.
2. **Data Cleaning** — identifying and addressing common data quality problems, including missing values, inconsistent values, duplicate records, incorrect data types, and potential outliers.

The goal is **not** to build a machine learning model. Instead, you will prepare a reliable and clean dataset that can be used in subsequent data analysis and machine learning tasks.

### 2. Learning Objectives

After completing this lab, students should be able to:

- Collect data from an external data repository.
- Load structured data into a Pandas DataFrame.
- Inspect the structure and characteristics of a dataset.
- Identify numerical and categorical variables.
- Detect missing and invalid values.
- Detect duplicate observations.
- Identify inconsistent categorical values.
- Check and correct data types.
- Detect potential outliers.
- Apply appropriate data cleaning techniques.
- Compare the dataset before and after cleaning.
- Document and justify data cleaning decisions.

---

# Part A. Data Collection

## Task 1. Identify a Data Source

Use the **Adult Census Income Dataset** provided by the UCI Machine Learning Repository.

Official source:

https://archive.ics.uci.edu/dataset/2/adult

The dataset contains demographic and employment-related information about individuals. The original task is to predict whether an individual's annual income is greater than \$50,000.

The target variable is:

```text
income
```

with possible values:

```text
<=50K
>50K
```

### Questions

Answer the following questions before loading the data:

1. Who collected the data?
2. Where does the dataset come from?
3. What is the purpose of collecting this data?
4. What does one row represent?
5. What is the target variable?
6. What types of variables are included in the dataset?
7. What potential data quality problems might you expect?

---

## Task 2. Obtain the Dataset

Download the dataset from the UCI repository.

You may download the CSV file manually or use Python tools to retrieve the dataset.

Create a project structure such as:

```text
data-preprocessing-lab/
│
├── data/
│   └── adult.csv
│
└── lab.ipynb
```

### Requirement

Your notebook must clearly document:

- Dataset name
- Data source
- Download date
- File name
- Number of observations
- Number of variables

---

# Part B. Initial Data Inspection

## Task 3. Load the Dataset

Load the dataset using Pandas.

```python
import pandas as pd
import numpy as np

df = pd.read_csv("data/adult.csv")
```

Display the first and last few observations.

```python
df.head()
df.tail()
```

### Questions

1. What does one observation represent?
2. How many observations are there?
3. How many variables are there?
4. Does the dataset contain a header row?
5. Are the column names meaningful and consistent?

---

## Task 4. Inspect the Dataset Structure

Use:

```python
df.shape
df.info()
df.dtypes
```

Generate descriptive statistics:

```python
df.describe()
```

For categorical variables:

```python
df.describe(include="object")
```

### Questions

1. Which variables are numerical?
2. Which variables are categorical?
3. Are any variables stored using an inappropriate data type?
4. Are there variables that should be treated as categorical even though they appear numerical?
5. Are there variables that require further investigation?

---

# Part C. Data Cleaning

## Task 5. Detect Missing Values

First, calculate missing values using Pandas:

```python
df.isnull().sum()
```

However, the Adult dataset uses `?` to represent missing values in some categorical variables.

Check for these values:

```python
(df == "?").sum()
```

Calculate the percentage of missing values for each variable.

```python
missing_count = (df == "?").sum()

missing_percentage = (
    missing_count / len(df) * 100
)

print(missing_percentage)
```

### Questions

1. Which variables contain missing values?
2. How many missing values does each variable contain?
3. What percentage of the observations is affected?
4. Why might `df.isnull().sum()` fail to identify all missing values in this dataset?

---

## Task 6. Standardize Missing Value Representation

Convert `?` into the standard Pandas missing value representation:

```python
df = df.replace("?", np.nan)
```

Verify the result:

```python
df.isnull().sum()
```

### Requirement

After this step, all missing values should be represented consistently as `NaN`.

---

# Part D. Handling Missing Values

## Task 7. Analyze Missing Values

For each variable containing missing values, investigate:

- Variable type
- Number of missing values
- Percentage of missing values
- Distribution of the variable
- Possible reason for missingness

Create a summary table:

| Variable | Data Type | Missing Count | Missing % | Treatment |
|---|---|---:|---:|---|
| workclass | Categorical | ... | ... | ... |
| occupation | Categorical | ... | ... | ... |
| native-country | Categorical | ... | ... | ... |

### Question

Before choosing a treatment, ask:

> Is the missing value itself potentially meaningful?

For example, an unknown occupation may represent a different situation from a randomly missing occupation.

---

## Task 8. Handle Missing Values

Compare at least two strategies.

### Strategy 1: Remove observations

```python
df_drop = df.dropna()
```

Compare:

```python
print("Original:", df.shape)
print("After dropping missing values:", df_drop.shape)
```

### Strategy 2: Imputation

For categorical variables, consider using the most frequent category:

```python
from sklearn.impute import SimpleImputer

imputer = SimpleImputer(strategy="most_frequent")
```

Alternatively, create a separate category such as:

```text
Unknown
```

### Questions

1. How much data is lost when removing incomplete observations?
2. What are the advantages and disadvantages of imputation?
3. Which strategy would you recommend for this dataset?
4. Justify your choice.

---

# Part E. Detecting Duplicate Records

## Task 9. Identify Duplicates

Check the number of duplicated observations:

```python
df.duplicated().sum()
```

Display duplicated rows:

```python
df[df.duplicated()]
```

Remove duplicates if appropriate:

```python
df = df.drop_duplicates()
```

Compare the dataset before and after removing duplicates.

### Questions

1. How many duplicate records are present?
2. Are duplicate records necessarily data errors?
3. What additional information might you need before deleting duplicates?
4. Should duplicates always be removed? Explain.

---

# Part F. Detecting Inconsistent Values

## Task 10. Inspect Categorical Variables

For each categorical variable, examine its unique values.

```python
for column in df.select_dtypes(include="object"):
    print("\n", column)
    print(df[column].unique())
```

Also examine the frequency of each category:

```python
for column in df.select_dtypes(include="object"):
    print("\n", column)
    print(df[column].value_counts())
```

Look for:

- Leading/trailing spaces
- Different capitalization
- Unexpected categories
- Misspelled values
- Special symbols
- Categories representing the same concept in different ways

### Example

Values such as:

```text
Private
 Private
private
```

should be investigated because they may represent the same category.

---

## Task 11. Standardize Categorical Values

Remove unnecessary whitespace:

```python
categorical_columns = df.select_dtypes(
    include="object"
).columns

for column in categorical_columns:
    df[column] = df[column].str.strip()
```

Recheck the unique values.

### Questions

1. Did removing whitespace change the number of unique categories?
2. Were any categories duplicated because of inconsistent formatting?
3. Why is categorical data cleaning important before encoding?

---

# Part G. Data Type Validation

## Task 12. Check Numerical Variables

Inspect the numerical variables:

```python
numeric_columns = df.select_dtypes(
    include=np.number
).columns

df[numeric_columns].describe()
```

Check whether numerical variables contain unexpected values.

For example:

```python
df["age"].min()
df["age"].max()
```

Repeat this for:

```text
age
fnlwgt
education-num
capital-gain
capital-loss
hours-per-week
```

### Questions

1. Are all numerical values within reasonable ranges?
2. Are there negative values where they should not exist?
3. Are there values that appear suspicious?
4. Should suspicious values automatically be deleted?

---

# Part H. Outlier Detection

## Task 13. Detect Potential Outliers

Use boxplots to inspect numerical variables.

```python
import matplotlib.pyplot as plt
import seaborn as sns

sns.boxplot(x=df["age"])
plt.show()
```

Repeat for:

```text
age
capital-gain
capital-loss
hours-per-week
```

Calculate the IQR:

\[
IQR = Q_3-Q_1
\]

Define the lower and upper bounds:

\[
Lower = Q_1-1.5IQR
\]

\[
Upper = Q_3+1.5IQR
\]

Implement a function:

```python
def detect_outliers_iqr(df, column):

    Q1 = df[column].quantile(0.25)
    Q3 = df[column].quantile(0.75)

    IQR = Q3 - Q1

    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR

    outliers = df[
        (df[column] < lower) |
        (df[column] > upper)
    ]

    return outliers
```

### Questions

1. Which variables contain potential outliers?
2. How many outliers are detected?
3. Are these values necessarily incorrect?
4. What domain knowledge would help you decide whether an observation is an error?

---

# Part I. Data Cleaning Decisions

## Task 14. Decide What Should Be Cleaned

For each identified problem, document your decision.

Create a table:

| Problem | Variable | Evidence | Action | Reason |
|---|---|---|---|---|
| Missing values | workclass | ... | ... | ... |
| Missing values | occupation | ... | ... | ... |
| Duplicate | ... | ... | ... | ... |
| Inconsistent values | ... | ... | ... | ... |
| Potential outlier | ... | ... | ... | ... |

### Important Principle

Do not automatically remove every unusual observation.

A value can be:

\[
\text{Unusual} \neq \text{Incorrect}
\]

For example, a very large `capital-gain` may be an extreme but valid observation.

Your task is to **identify potential problems and justify the cleaning decision**, not simply delete unusual values.

---

# Part J. Final Clean Dataset

## Task 15. Create the Clean Dataset

After completing the previous steps, create a final cleaned DataFrame:

```python
clean_df = df.copy()
```

The final dataset should:

- Use consistent missing-value representations.
- Have appropriate data types.
- Have consistent categorical values.
- Have duplicate records appropriately handled.
- Have clearly documented decisions regarding potential outliers.
- Preserve valid observations whenever possible.

Save the cleaned dataset:

```python
clean_df.to_csv(
    "data/adult_clean.csv",
    index=False
)
```

---

# Part K. Before-and-After Comparison

## Task 16. Compare the Raw and Cleaned Data

Create a summary table:

| Metric | Raw Data | Cleaned Data |
|---|---:|---:|
| Number of rows | | |
| Number of columns | | |
| Missing values | | |
| Duplicate records | | |
| Number of categorical variables | | |
| Number of numerical variables | | |

### Questions

1. How many observations were removed?
2. How many missing values remain?
3. How many duplicate records remain?
4. Which variables changed during cleaning?
5. Did cleaning substantially change the dataset?
6. What information might have been lost during cleaning?

---

# Part L. Data Cleaning Report

Prepare a short report summarizing your work.

The report should contain the following sections:

### 1. Data Source

Describe:

- Dataset name
- Source
- Data collection context
- Number of observations
- Number of variables

### 2. Data Quality Assessment

Describe the problems identified:

- Missing values
- Duplicates
- Inconsistent values
- Incorrect data types
- Potential outliers

### 3. Cleaning Decisions

For each problem, explain:

- What you found
- What action you took
- Why you selected that action
- What alternatives you considered

### 4. Before vs. After

Compare the raw and cleaned datasets.

### 5. Reflection

Answer:

> Which data cleaning decision was the most difficult to make, and why?

---

# Final Challenge

You are given a new dataset with no documentation other than the raw data file.

Design a **general data cleaning workflow** that could be applied to a similar dataset.

Your workflow should include:

```text
Data Source
     ↓
Data Collection
     ↓
Data Loading
     ↓
Initial Inspection
     ↓
Missing Value Detection
     ↓
Duplicate Detection
     ↓
Data Type Validation
     ↓
Categorical Consistency
     ↓
Range Validation
     ↓
Outlier Investigation
     ↓
Cleaning Decisions
     ↓
Clean Dataset
     ↓
Data Quality Report
```

You should be able to explain **why each step is necessary**.

---

# Submission Requirements

Submit:

1. `EX21_YourStudentID.ipynb`
2. A short data cleaning report

The notebook must contain:

- Python code
- Outputs
- Visualizations where appropriate
- Answers to all questions
- Clear explanations of cleaning decisions

The final cleaned dataset must be reproducible from the original dataset using the code in your notebook.

---

## Key Principle

The objective of data cleaning is **not to make the dataset look perfect**.

The objective is to produce a dataset that is:

\[
\boxed{
\text{Accurate}
+
\text{Consistent}
+
\text{Reliable}
+
\text{Suitable for Analysis}
}
\]

while preserving as much valid information as possible.