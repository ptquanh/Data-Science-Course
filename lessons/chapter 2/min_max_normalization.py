from sklearn.preprocessing import MinMaxScaler
data = [[-1, 2], [-0.5, 6], [0, 10], [1, 18]]
scaler = MinMaxScaler()
# scaler.fit(data) # Hãy comment dòng này và quan sát kết quả của các lệnh print bên dưới
print("Fit result:", scaler.fit(data))
print("Data max:", scaler.data_max_)
print("Transformed data:", scaler.transform(data))
print("Transformed [[2, 2]]:", scaler.transform([[2, 2]]))