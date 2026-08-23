import time
import random
import re
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def setup_driver():
    """
    Khởi tạo trình duyệt Chrome với Selenium.
    Đã cấu hình các option để mô phỏng người dùng thật và tránh bị LinkedIn chặn.
    """
    options = webdriver.ChromeOptions()
    # Nếu muốn chạy ẩn (không hiện cửa sổ Chrome), hãy bỏ comment dòng bên dưới:
    # options.add_argument('--headless') 
    
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    # Fake User-Agent để tránh bị nhận diện là bot
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_argument("--window-size=1920,1080")
    
    driver = webdriver.Chrome(options=options)
    return driver

def login_with_cookie(driver, li_at_cookie):
    """
    Sử dụng cookie 'li_at' để đăng nhập tự động vào LinkedIn.
    """
    print("[*] Đang thiết lập phiên đăng nhập bằng Cookie...")
    driver.get("https://www.linkedin.com")
    time.sleep(random.uniform(2, 4))
    
    # Thêm cookie li_at
    driver.add_cookie({
        "name": "li_at",
        "value": li_at_cookie,
        "domain": ".linkedin.com"
    })
    
    # Refresh để áp dụng trạng thái đăng nhập
    driver.refresh()
    time.sleep(random.uniform(3, 5))
    print("[*] Đã cấu hình Cookie xong!")

def get_job_links(driver, root_url, max_links=10):
    """
    Cào các link công việc (job links) từ trang tìm kiếm gốc.
    Đã cập nhật để hỗ trợ cả giao diện lúc CHƯA đăng nhập và ĐÃ đăng nhập.
    """
    print(f"[*] Đang truy cập link gốc: {root_url}")
    driver.get(root_url)
    
    # Nghỉ ngẫu nhiên 6-10 giây vì giao diện đã đăng nhập (React) load rất chậm
    time.sleep(random.uniform(6, 10)) 
    
    # Cuộn trang xuống từ từ để tải thêm các công việc
    print("[*] Đang đợi dữ liệu render...")
    for _ in range(3):
        # Cuộn cửa sổ tổng
        driver.execute_script("window.scrollBy(0, 800);")
        # Cuộn thanh cuộn bên trái (của giao diện đã đăng nhập nếu có)
        try:
            driver.execute_script("document.querySelector('.jobs-search-results-list').scrollBy(0, 800);")
        except:
            pass
        time.sleep(random.uniform(1, 2))
    
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    # Tìm các thẻ chứa link công việc
    job_cards = soup.find_all('a', href=True)
    
    links = []
    for card in job_cards:
        href = card['href']
        # Lọc ra các link thực sự là link chi tiết công việc
        # Khi đăng nhập, link có thể là /jobs/view/ hoặc chứa tham số currentJobId
        if ('/jobs/view/' in href or 'currentJobId=' in href) and href not in links and not href.startswith('#'):
            clean_link = href.split('?')[0] if '/jobs/view/' in href else href
            
            if clean_link.startswith('http'):
                full_link = clean_link
            else:
                full_link = f"https://www.linkedin.com{clean_link}"
            
            if full_link not in links:
                links.append(full_link)
                
        if len(links) >= max_links:
            break
            
    if len(links) == 0:
        print("[-] LỖI: Không tìm thấy link nào. Đang lưu ảnh màn hình (debug_error.png) và HTML (debug_error.html) để kiểm tra...")
        driver.save_screenshot("debug_error.png")
        with open("debug_error.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
            
    print(f"[*] Đã tìm thấy {len(links)} links liên quan.")
    return links

def extract_job_details(driver, job_url):
    """
    Truy cập vào từng link công việc để lấy thông tin chi tiết.
    """
    print(f"\n[+] Đang cào dữ liệu từ: {job_url}")
    try:
        driver.get(job_url)
        time.sleep(random.uniform(3, 6)) # Nghỉ ngẫu nhiên tránh bị block
        
        # Click nút "Show more" nếu có để lấy được toàn bộ phần Description
        try:
            show_more_button = driver.find_element(By.CSS_SELECTOR, "button[aria-label='Show more, visually expands previously read content above']")
            show_more_button.click()
            time.sleep(1)
        except:
            pass # Không có nút show more thì bỏ qua
            
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # --- Bắt đầu bóc tách dữ liệu ---
        def get_text_safe(selector, attrs=None):
            try:
                element = soup.find(selector, attrs)
                return element.text.strip() if element else "Không có dữ liệu"
            except:
                return "Không có dữ liệu"
                
        # Tiêu đề
        title = get_text_safe('h1', {'class': 'top-card-layout__title'})
        
        # Công ty
        company = get_text_safe('a', {'class': 'topcard__org-name-link'})
        if company == "Không có dữ liệu":
             company = get_text_safe('span', {'class': 'topcard__flavor'})

        # Vị trí / Địa điểm
        location = get_text_safe('span', {'class': 'topcard__flavor--bullet'})
        
        # Thời gian đăng (nếu cần phân tích trend)
        posted_time_element = soup.find('span', {'class': 'posted-time-ago__text'})
        posted_time = posted_time_element.text.strip() if posted_time_element else "Không có dữ liệu"
        
        # Description (Mô tả công việc & Yêu cầu)
        description_div = soup.find('div', {'class': 'show-more-less-html__markup'})
        description = description_div.text.strip() if description_div else "Không có dữ liệu"

        # Mức lương (LinkedIn hiếm khi có lương công khai)
        salary = get_text_safe('div', {'class': 'salary-compensation'})
        
        # Nếu thẻ HTML không có, dùng Regex để quét bên trong phần mô tả công việc
        if salary == "Không có dữ liệu" and description != "Không có dữ liệu":
            salary_patterns = [
                r'(?i)(lương|salary)[\s:]{1,3}([\d\.\,]+\s*-\s*[\d\.\,]+\s*(triệu|tr|vnd|vnđ|usd|\$|m))',
                r'(?i)(lương|salary|up to)[\s:]{1,3}([\d\.\,]+\s*(triệu|tr|vnd|vnđ|usd|\$|m))',
                r'(?i)\$[\d\.\,]+[kK]?'
            ]
            for pattern in salary_patterns:
                match = re.search(pattern, description)
                if match:
                    salary = f"Tìm thấy trong mô tả: {match.group(0).strip()}"
                    break
        
        # Các thông tin phụ: Cấp độ (Seniority), Loại CV (Full-time), Chức năng (Job function)
        criteria_list = soup.find_all('li', {'class': 'description__job-criteria-item'})
        seniority = "Không có dữ liệu"
        employment_type = "Không có dữ liệu"
        job_function = "Không có dữ liệu"
        
        for item in criteria_list:
            header = item.find('h3').text.strip() if item.find('h3') else ""
            value = item.find('span').text.strip() if item.find('span') else ""
            
            if "Seniority level" in header:
                seniority = value
            elif "Employment type" in header:
                employment_type = value
            elif "Job function" in header:
                job_function = value

        return {
            "Tiêu đề (Job Title)": title,
            "Tên công ty (Company)": company,
            "Địa điểm (Location)": location,
            "Loại công việc (Type)": employment_type,
            "Kinh nghiệm (Seniority)": seniority,
            "Ngành nghề (Function)": job_function,
            "Mức lương (Salary)": salary,
            "Thời gian đăng (Posted Time)": posted_time,
            "Mô tả & Yêu cầu (Description)": description,
            "Link gốc (URL)": job_url
        }
        
    except Exception as e:
        print(f"[-] Lỗi khi cào {job_url}: {e}")
        return None

def main():
    # 1. Link gốc của bạn (Link tìm kiếm các công việc AI)
    # Ở đây tôi ví dụ tìm từ khóa "AI Engineer" hoặc "Artificial Intelligence"
    root_link = "https://www.linkedin.com/jobs/search?keywords=AI&location=Vietnam&geoId=104195383&trk=public_jobs_jobs-search-bar_search-submit&position=1&pageNum=0"
    
    # 2. TÙY CHỌN: Đăng nhập bằng Cookie (li_at)
    # Hướng dẫn lấy li_at: F12 -> Application (hoặc Storage) -> Cookies -> https://www.linkedin.com -> tìm biến li_at
    # CẢNH BÁO: Rủi ro bị khóa tài khoản nếu cào quá nhiều. Khuyên dùng nick phụ (Clone).
    # Để trống ("") nếu bạn không muốn đăng nhập.
    # LI_AT_COOKIE = "AQEDAUULKRIFX1JoAAABoBKatNkAAAGgNqc42VYAM1mU4VhaRXqQHZEmPmx4XyTL532udSj_AEO3Ym2Q0nqIxmhfFc27ujv67U0X-Q1H50ND21E2iHlvcNB1yN1_9R-GfK2CqfBjTPzfmEWmxPH8b-21-Ic0Lch8BRgrCfJfC8pcNxAVH"
    LI_AT_COOKIE = ""
    
    print("==================================================")
    print("🤖 BẮT ĐẦU CÀO DỮ LIỆU LINKEDIN CHO KHOA HỌC DỮ LIỆU")
    print("==================================================")
    
    driver = setup_driver()
    
    if LI_AT_COOKIE.strip() != "":
        login_with_cookie(driver, LI_AT_COOKIE)
        
    all_jobs_data = []
    
    try:
        # Bước 1: Lấy danh sách 10 links liên quan từ link gốc
        job_links = get_job_links(driver, root_link, max_links=10)
        
        # Bước 2: Duyệt qua từng link và lấy dữ liệu chi tiết
        for i, link in enumerate(job_links, start=1):
            print(f"\n--- Tiến độ: {i}/{len(job_links)} ---")
            job_data = extract_job_details(driver, link)
            if job_data:
                all_jobs_data.append(job_data)
                
        # Bước 3: Lưu thành file CSV (.csv)
        if all_jobs_data:
            df = pd.DataFrame(all_jobs_data)
            output_file = "AI_Job_Postings.csv"
            df.to_csv(output_file, index=False, encoding='utf-8-sig')
            
            print("\n==================================================")
            print(f"✅ THÀNH CÔNG! Đã lưu {len(all_jobs_data)} bản ghi vào file: '{output_file}'")
            print("💡 Gợi ý phân tích dữ liệu cho môn học:")
            print(" - Phân tích tần suất từ khóa (Word Cloud) từ cột 'Mô tả & Yêu cầu' (VD: Python, TensorFlow, PyTorch).")
            print(" - Vẽ biểu đồ tròn (Pie Chart) phân bố 'Kinh nghiệm (Seniority)'.")
            print(" - Vẽ biểu đồ cột (Bar Chart) thống kê các 'Địa điểm (Location)' tuyển nhiều AI nhất.")
            print("==================================================")
        else:
            print("\n❌ Không thu thập được dữ liệu nào. Có thể cấu trúc HTML của LinkedIn đã thay đổi hoặc bị chặn IP.")
            
    finally:
        driver.quit() # Đảm bảo đóng trình duyệt sau khi chạy xong

if __name__ == "__main__":
    main()
