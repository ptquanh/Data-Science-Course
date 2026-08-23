import sys
import requests
import pandas as pd

# Cấu hình UTF-8 để hiển thị tiếng Việt không bị lỗi trên Windows
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

def crawl_api_data():
    print("==================================================")
    print("[*] BAT DAU CAO DU LIEU TU API")
    print("==================================================")
    
    # 1. Khai báo URL của API (Ví dụ sử dụng JSONPlaceholder)
    # Trong bài thi, bạn thay đường link này bằng API mà đề bài cung cấp
    api_url = "https://jsonplaceholder.typicode.com/users"
    print(f"[*] Đang gửi GET request tới: {api_url}")
    
    try:
        # 2. Gửi yêu cầu lấy dữ liệu
        response = requests.get(api_url)
        
        # Kiểm tra trạng thái trả về (Mã 200 là thành công)
        if response.status_code == 200:
            print("[*] Web phản hồi thành công (Status 200). Đang trích xuất JSON...")
            
            # 3. Ép kiểu dữ liệu sang JSON (dạng Dictionary/List trong Python)
            json_data = response.json()
            
            # 4. Chuyển JSON thành Bảng (Pandas DataFrame)
            df = pd.DataFrame(json_data)
            
            # (Tuỳ chọn) Rút gọn bảng: Chỉ lấy các cột cần thiết
            # Lưu ý: Xem cấu trúc JSON trả về để điền tên cột cho đúng
            df_short = df[['id', 'name', 'username', 'email', 'phone', 'website']]
            
            # 5. Lưu dữ liệu ra file CSV
            output_file = "API_Data.csv"
            df_short.to_csv(output_file, index=False, encoding='utf-8-sig')
            
            print("==================================================")
            print(f"[*] THANH CONG! Da luu {len(df_short)} ban ghi vao file '{output_file}'")
            print("==================================================")
            
            # In thử dữ liệu ra màn hình để kiểm tra
            print("\n--- Bản xem trước dữ liệu ---")
            print(df_short.head())
            
        else:
            print(f"[-] LOI: API tu choi truy cap. Ma loi HTTP: {response.status_code}")
            
    except Exception as e:
        print(f"[-] LOI KET NOI: Khong the truy cap API. Chi tiet: {e}")

if __name__ == "__main__":
    crawl_api_data()
