# LAB: DATA PREPROCESSING WITH THE STUDENT PERFORMANCE DATASET

## 1. Lab Overview

In this lab, you will work with the **Student Performance Dataset** from the UCI Machine Learning Repository.

The lab focuses on the practical steps required to collect, inspect, clean, and prepare real-world data for subsequent data analysis and machine learning tasks.

Rather than directly building a predictive model, the main objective is to answer the following question:

> **How can we transform a raw dataset into a clean, consistent, and analysis-ready dataset?**

The lab covers:

- Data collection
- Data understanding
- Data quality assessment
- Missing-value detection
- Duplicate detection
- Data type validation
- Categorical and ordinal variables
- Range validation
- Outlier detection
- Data cleaning
- Feature transformation
- Data encoding
- Feature scaling
- Quantile-based discretization
- Data leakage
- Construction of a preprocessing pipeline

---

# 2. Dataset

The dataset used in this lab is the **Student Performance Dataset** from the UCI Machine Learning Repository.

Official source:

https://archive.ics.uci.edu/dataset/320/student%2Bperformance

The dataset contains information about students from two Portuguese schools. The data include:

- Student demographic information
- Family background
- Social and lifestyle information
- School-related information
- Previous academic performance
- Final grades

The dataset contains separate files for:

- Mathematics (`student-mat.csv`)
- Portuguese language (`student-por.csv`)

For this lab, we will use:

```text
student-mat.csv
```

The target variable is:

```text
G3
```

which represents the student's final grade.

The final grade ranges from:

\[
0 \leq G3 \leq 20
\]

---

# 3. Learning Objectives

After completing this lab, students should be able to:

1. Obtain a dataset from a public data repository.
2. Understand the meaning and structure of dataset variables.
3. Identify numerical, categorical, and ordinal variables.
4. Assess the quality of a dataset.
5. Detect missing values and understand how missingness is represented.
6. Detect duplicate observations.
7. Validate data types and value ranges.
8. Detect potentially invalid observations.
9. Identify and investigate outliers.
10. Apply appropriate data cleaning techniques.
11. Encode categorical variables.
12. Apply feature scaling.
13. Perform quantile-based discretization.
14. Avoid data leakage during preprocessing.
15. Build a reproducible preprocessing pipeline.

---

# Part A. Data Collection

## Task 1. Identify the Data Source

Visit the UCI Machine Learning Repository page:

https://archive.ics.uci.edu/dataset/320/student%2Bperformance

Answer the following questions:

1. Who collected the data?
2. Where was the data collected?
3. What population does the dataset represent?
4. What was the purpose of collecting the data?
5. How many observations are included?
6. How many attributes are included?
7. What are the two subject-specific datasets provided by UCI?

Write a short paragraph describing the dataset.

---

## Task 2. Download and Load the Dataset

Download `student-mat.csv`.

The dataset uses semicolon (`;`) as the delimiter.

Load the dataset using Pandas:

```python
import pandas as pd
import numpy as np

df = pd.read_csv(
    "student-mat.csv",
    sep=";"
)
```

Display the first five observations:

```python
df.head()
```

Also display the last five observations:

```python
df.tail()
```

---

# Part B. Initial Data Understanding

## Task 3. Inspect the Dataset

Use the following commands:

```python
df.shape
df.info()
df.describe()
df.describe(include="object")
```

Answer:

1. How many rows are in the dataset?
2. How many columns are there?
3. Which variables are numerical?
4. Which variables are categorical?
5. Which variables are ordinal?
6. Which variable is the target?
7. Are there any unexpected data types?

---

# Part C. Understanding Feature Types

## Task 4. Numerical, Categorical, and Ordinal Variables

Classify the following variables.

| Variable     | Type |
| ------------ | ---- |
| `age`        | ?    |
| `sex`        | ?    |
| `school`     | ?    |
| `studytime`  | ?    |
| `traveltime` | ?    |
| `famrel`     | ?    |
| `freetime`   | ?    |
| `goout`      | ?    |
| `G1`         | ?    |
| `G2`         | ?    |
| `G3`         | ?    |

Consider the following question:

> Is every variable represented by numbers necessarily a numerical variable?

For example:

```text
studytime = 1, 2, 3, 4
```

The values are numeric, but the variable represents ordered categories describing the amount of study time.

Discuss whether `studytime` should be treated as:

- Numerical
- Categorical
- Ordinal categorical

and justify your answer.

---

# Part D. Data Quality Assessment

## Task 5. Missing Values

Check for missing values:

```python
df.isnull().sum()
```

Calculate the percentage of missing values:

```python
missing_count = df.isnull().sum()

missing_percentage = (
    missing_count / len(df) * 100
)

missing_summary = pd.DataFrame({
    "Missing Count": missing_count,
    "Missing Percentage": missing_percentage
})

missing_summary
```

### Questions

1. Does the dataset contain missing values?
2. Which variables contain missing values?
3. If there are no missing values, does this mean that the dataset is perfect?
4. What other types of data quality problems should we investigate?

---

# Part E. Duplicate Records

## Task 6. Detect Duplicates

Check for duplicate observations:

```python
df.duplicated().sum()
```

Display duplicated rows:

```python
df[df.duplicated()]
```

If duplicates exist, investigate them before deciding whether to remove them.

```python
df = df.drop_duplicates()
```

### Questions

1. How many duplicate records are present?
2. Are duplicate records necessarily incorrect?
3. What information would you need before deleting duplicate records?

---

# Part F. Data Type Validation

## Task 7. Check Data Types

Display all data types:

```python
df.dtypes
```

Identify variables whose data type may not correctly represent their meaning.

For example:

```text
school
sex
address
famsize
Pstatus
```

are categorical variables even though they may be represented using strings.

Similarly:

```text
studytime
traveltime
famrel
freetime
goout
Dalc
Walc
health
```

contain numerical codes representing ordered categories.

### Task

Create three lists:

```python
numerical_features = [...]

categorical_features = [...]

ordinal_features = [...]
```

Explain why each variable belongs to its respective group.

---

# Part G. Categorical Data Inspection

## Task 8. Explore Categorical Variables

For each categorical variable, display the unique values.

```python
categorical_columns = df.select_dtypes(
    include="object"
).columns

for column in categorical_columns:
    print(column)
    print(df[column].unique())
    print()
```

Display category frequencies:

```python
for column in categorical_columns:
    print("\n", column)
    print(df[column].value_counts())
```

Look for:

- Unexpected categories
- Spelling errors
- Inconsistent capitalization
- Leading/trailing spaces
- Unexpected symbols
- Categories with extremely low frequency

### Question

Why is checking categorical values important before applying encoding?

---

# Part H. Range Validation

## Task 9. Validate Numerical Ranges

Real-world datasets may contain values that are technically numerical but logically invalid.

Use domain knowledge to validate the following variables:

| Variable     | Expected Range |
| ------------ | -------------- |
| `age`        | 15--22         |
| `studytime`  | 1--4           |
| `traveltime` | 1--4           |
| `famrel`     | 1--5           |
| `freetime`   | 1--5           |
| `goout`      | 1--5           |
| `Dalc`       | 1--5           |
| `Walc`       | 1--5           |
| `health`     | 1--5           |
| `G1`         | 0--20          |
| `G2`         | 0--20          |
| `G3`         | 0--20          |

For example:

```python
df["age"].min(), df["age"].max()
```

Check the grade variables:

```python
for column in ["G1", "G2", "G3"]:
    print(
        column,
        df[column].min(),
        df[column].max()
    )
```

### Task

Write code to identify observations that violate the expected ranges.

For example:

```python
invalid_age = df[
    (df["age"] < 15) |
    (df["age"] > 22)
]
```

### Questions

1. Are there invalid values?
2. What should you do if an invalid value is found?
3. Should the observation always be deleted?
4. What additional information would you need before making that decision?

---

# Part I. Outlier Detection

## Task 10. Visualize Numerical Variables

Create histograms for:

```text
age
absences
G1
G2
G3
```

Example:

```python
import matplotlib.pyplot as plt
import seaborn as sns

sns.histplot(df["absences"])
plt.show()
```

Create boxplots:

```python
sns.boxplot(x=df["absences"])
plt.show()
```

Repeat for:

```text
age
absences
G1
G2
G3
```

---

## Task 11. Detect Outliers Using IQR

For a numerical variable \(X\):

\[
IQR = Q_3-Q_1
\]

The lower and upper bounds are:

\[
Lower = Q_1-1.5IQR
\]

\[
Upper = Q_3+1.5IQR
\]

An observation is considered a potential outlier when:

\[
X < Lower
\]

or

\[
X > Upper.
\]

Implement:

```python
def detect_outliers_iqr(df, column):

    Q1 = df[column].quantile(0.25)
    Q3 = df[column].quantile(0.75)

    IQR = Q3 - Q1

    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR

    return df[
        (df[column] < lower) |
        (df[column] > upper)
    ]
```

Apply the function to:

```text
age
absences
G1
G2
G3
```

### Questions

1. Which variables contain potential outliers?
2. Which variable has the largest number of potential outliers?
3. Are all statistical outliers errors?
4. For `absences`, could a very large value be a valid observation?
5. What is the difference between an outlier and an invalid value?

---

# Part J. Quantiles and Percentiles

## Task 12. Calculate Quantiles

Calculate the following quantiles for `absences`:

```python
df["absences"].quantile(
    [0.01, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
)
```

Explain the meaning of:

- 25th percentile
- 50th percentile
- 75th percentile
- 90th percentile
- 95th percentile
- 99th percentile

Recall:

\[
P\_{50} = \text{Median}
\]

---

# Part K. Quantile-Based Discretization

## Task 13. Create Absence Groups

Use quantile-based discretization to divide `absences` into four groups:

```python
df["absence_group"] = pd.qcut(
    df["absences"],
    q=4,
    labels=[
        "Low",
        "Medium",
        "High",
        "Very High"
    ]
)
```

Check the result:

```python
df["absence_group"].value_counts()
```

### Questions

1. Do the four groups contain approximately the same number of students?
2. What determines the boundaries of each group?
3. How is `qcut()` different from equal-width binning?
4. What are the advantages and disadvantages of quantile-based discretization?

---

# Part L. Handling Categorical Variables

## Task 14. One-Hot Encoding

Select several nominal categorical variables:

```python
nominal_features = [
    "school",
    "sex",
    "address",
    "famsize",
    "Pstatus"
]
```

Apply one-hot encoding:

```python
encoded_df = pd.get_dummies(
    df,
    columns=nominal_features
)
```

Compare the number of columns before and after encoding.

```python
print("Before:", df.shape)
print("After :", encoded_df.shape)
```

### Questions

1. Why does one-hot encoding increase the number of columns?
2. Why should nominal categories generally not be encoded as `1, 2, 3, ...`?
3. What problem can occur when a categorical variable has many unique categories?

---

# Part M. Ordinal Variables

## Task 15. Handling Ordinal Features

Some variables represent ordered categories.

For example:

```text
studytime:
1 = <2 hours
2 = 2--5 hours
3 = 5--10 hours
4 = >10 hours
```

Because the categories have a natural order, ordinal encoding may be appropriate.

Create an appropriate representation for `studytime`.

### Questions

1. Why is ordinal encoding potentially more appropriate than one-hot encoding for `studytime`?
2. Is the numerical difference between category 1 and category 2 necessarily the same as the difference between category 3 and category 4?
3. What assumptions are made when ordinal categories are represented numerically?

---

# Part N. Feature Scaling

## Task 16. Standardization

Select numerical features:

```python
numerical_features = [
    "age",
    "absences",
    "G1",
    "G2",
    "G3"
]
```

Apply StandardScaler:

```python
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()

scaled_data = scaler.fit_transform(
    df[numerical_features]
)
```

Standardization uses:

\[
z = \frac{x-\mu}{\sigma}
\]

### Task

Verify the mean and standard deviation after scaling.

---

## Task 17. Min-Max Scaling

Apply Min-Max Scaling:

```python
from sklearn.preprocessing import MinMaxScaler

scaler = MinMaxScaler()

scaled_data = scaler.fit_transform(
    df[numerical_features]
)
```

The transformation is:

\[
x' =
\frac{x-x*{\min}}
{x*{\max}-x\_{\min}}
\]

### Questions

1. What is the approximate range after Min-Max Scaling?
2. How does Standardization differ from Min-Max Scaling?
3. Which method is more sensitive to outliers?
4. Why might scaling be necessary for some machine learning algorithms?

---

# Part O. Data Leakage

## Task 18. Train/Test Split

Suppose we want to predict `G3`.

Separate features and target:

```python
X = df.drop(columns=["G3"])
y = df["G3"]
```

Split the data:

```python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)
```

### Important Rule

Preprocessing parameters must be learned **only from the training set**.

Correct:

```text
Training Data
      |
      v
fit preprocessing
      |
      +----> transform Training Data
      |
      +----> transform Test Data
```

Incorrect:

```text
Training + Test Data
        |
        v
fit preprocessing
```

### Question

Explain why fitting a scaler or imputer on the complete dataset before splitting can cause data leakage.

---

# Part P. Feature Leakage in Student Performance

## Task 19. Investigate `G1` and `G2`

The variables:

```text
G1
G2
G3
```

represent:

- `G1`: first-period grade
- `G2`: second-period grade
- `G3`: final grade

Investigate the relationship between them:

```python
df[["G1", "G2", "G3"]].corr()
```

Create a heatmap:

```python
sns.heatmap(
    df[["G1", "G2", "G3"]].corr(),
    annot=True
)

plt.show()
```

### Discussion

Consider the following question:

> If the objective is to predict a student's final grade early in the academic year, should `G2` and `G1` always be included as input features?

Discuss the difference between:

- A useful predictive feature
- A feature that causes information leakage
- A feature that is unavailable at prediction time

---

# Part Q. Build a Preprocessing Pipeline

## Task 20. Create a Reproducible Pipeline

Construct a preprocessing pipeline using:

- `SimpleImputer`
- `StandardScaler`
- `OneHotEncoder`
- `ColumnTransformer`
- `Pipeline`

Example:

```python
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    StandardScaler,
    OneHotEncoder
)

numeric_pipeline = Pipeline([
    (
        "imputer",
        SimpleImputer(strategy="median")
    ),
    (
        "scaler",
        StandardScaler()
    )
])

categorical_pipeline = Pipeline([
    (
        "imputer",
        SimpleImputer(strategy="most_frequent")
    ),
    (
        "encoder",
        OneHotEncoder(
            handle_unknown="ignore"
        )
    )
])
```

Combine the pipelines:

```python
preprocessor = ColumnTransformer([
    (
        "num",
        numeric_pipeline,
        numerical_features
    ),
    (
        "cat",
        categorical_pipeline,
        categorical_features
    )
])
```

Fit only on training data:

```python
preprocessor.fit(X_train)
```

Transform both datasets:

```python
X_train_processed = (
    preprocessor.transform(X_train)
)

X_test_processed = (
    preprocessor.transform(X_test)
)
```

---

# Part R. Final Data Quality Assessment

## Task 21. Compare Before and After Preprocessing

Create a summary:

| Property              | Raw Dataset | Cleaned Dataset |
| --------------------- | ----------: | --------------: |
| Number of rows        |             |                 |
| Number of columns     |             |                 |
| Missing values        |             |                 |
| Duplicate records     |             |                 |
| Numerical variables   |             |                 |
| Categorical variables |             |                 |
| Potential outliers    |             |                 |

Explain the major changes.

---

# Part S. Final Challenge

Build a complete preprocessing workflow for the Student Performance Dataset.

Your workflow should contain:

```text
Data Collection
       ↓
Data Loading
       ↓
Data Understanding
       ↓
Data Quality Assessment
       ↓
Missing Value Check
       ↓
Duplicate Check
       ↓
Data Type Validation
       ↓
Range Validation
       ↓
Categorical Consistency
       ↓
Outlier Investigation
       ↓
Quantile Analysis
       ↓
Discretization
       ↓
Categorical Encoding
       ↓
Feature Scaling
       ↓
Train/Test Split
       ↓
Preprocessing Pipeline
       ↓
Clean / Processed Dataset
```

For every preprocessing step, you must answer:

> **What problem are we solving?**

and:

> **Why is this particular preprocessing method appropriate?**

---

# Part T. Discussion Questions

Answer the following questions in your notebook.

1. What is the difference between data cleaning and data transformation?
2. Why is understanding the meaning of a variable important before preprocessing it?
3. Why is `studytime` potentially better treated as an ordinal variable than as a continuous numerical variable?
4. What is the difference between an invalid value and an outlier?
5. Should all outliers be removed?
6. Why can quantile-based discretization be useful?
7. What is the difference between nominal and ordinal categorical variables?
8. When should one-hot encoding be used?
9. Why is feature scaling necessary for some algorithms but unnecessary for others?
10. What is data leakage?
11. Why must preprocessing parameters be learned from the training set only?
12. Why can `G1` and `G2` potentially cause information leakage when predicting `G3`?
13. Does a dataset with no missing values necessarily mean that no data cleaning is required?
14. Which preprocessing step required the most domain knowledge?
15. Which cleaning decision would have the greatest potential impact on the final analysis?

---

# Submission Requirements

Submit:

### 1. Jupyter Notebook

The notebook must contain:

- Python code
- Outputs
- Visualizations
- Answers to questions
- Explanations of preprocessing decisions

### 2. Cleaned Dataset

Save the final dataset as:

```text
student_mat_clean.csv
```

### 3. Short Report

The report should contain:

1. Dataset description
2. Data quality assessment
3. Cleaning methods
4. Transformation methods
5. Before/after comparison
6. Discussion of potential data leakage
7. Final conclusions

---

# Grading Rubric

| Component                         |   Weight |
| --------------------------------- | -------: |
| Data collection and understanding |      10% |
| Initial data inspection           |      10% |
| Data quality assessment           |      15% |
| Missing values and duplicates     |      10% |
| Data type and range validation    |      15% |
| Outlier analysis                  |      10% |
| Quantile and discretization       |      10% |
| Encoding                          |      10% |
| Scaling and pipeline              |       5% |
| Discussion and interpretation     |       5% |
| **Total**                         | **100%** |

---

# Key Takeaway

Data preprocessing is not simply a sequence of Python commands.

A good preprocessing process requires:

\[
\boxed{
\text{Understand the Data}
\rightarrow
\text{Identify Problems}
\rightarrow
\text{Choose Appropriate Methods}
\rightarrow
\text{Validate the Results}
}
\]

The objective is not to make the dataset ``perfect''. The objective is to make the data **reliable, consistent, meaningful, and suitable for the intended analysis or machine learning task**.
