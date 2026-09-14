# Chương 6: Hệ thống gợi ý

> Nguồn: `Chapter 6 Recommendation Systems.pdf`  
> Số trang/slide: 50

---

## Slide 1: Chương 6: Hệ thống gợi ý

---

## Slide 2: Nội dung chính

1. Giới thiệu hệ thống gợi ý 2. Mô hình cho hệ thống gợi ý 3. Lọc dựa trên nội dung 4. Lọc cộng tác

---

## Slide 3: Giới thiệu hệ thống gợi ý

Hệ thống gợi ý (Recommender Systems - RSs) cung cấp cho người dùng các danh sách mục được cá nhân hóa và sắp hạng.

Gợi ý trong tìm kiếm

Sản phẩm, website, blog, bài báo/tin tức, …

Nguồn: https://web.stanford.edu/class/cs246/

---

## Slide 4: Giới thiệu hệ thống gợi ý

Hai nhóm chính:

- Hệ thống dựa trên nội dung xem xét các thuộc tính của những mục được gợi ý.
  - Ví dụ, nếu một người dùng Netflix đã xem nhiều phim cao bồi, hệ thống có thể gợi ý một phim khác được phân loại thuộc thể loại “cao bồi”.
- Hệ thống lọc cộng tác gợi ý mục dựa trên độ tương đồng giữa người dùng và/hoặc giữa các mục. Một người dùng sẽ được gợi ý những mục mà các người dùng tương tự ưa thích.

---

## Slide 5: Mô hình cho hệ thống gợi ý

---

## Slide 6: Mô hình cho hệ thống gợi ý

Ma trận tiện ích (Utility Matrix)

- Có hai loại thực thể: người dùng (users) và mục/sản phẩm (items).
- Người dùng có mức độ ưa thích khác nhau với từng mục; các sở thích này cần được suy ra từ dữ liệu.
- Dữ liệu được biểu diễn bằng ma trận tiện ích; mỗi cặp người dùng–mục có một giá trị thể hiện mức độ người dùng ưa thích mục đó.

---

## Slide 7: Mô hình cho hệ thống gợi ý

Ma trận tiện ích: mục tiêu của hệ thống gợi ý là dự đoán các ô còn trống trong ma trận. Ví dụ:

- Ma trận tiện ích có thể biểu diễn điểm người dùng chấm cho phim trên thang 1–5, trong đó 5 là cao nhất. Ô trống nghĩa là người dùng chưa đánh giá phim đó.
- Tên phim được viết tắt: HP1, HP2, HP3 cho Harry Potter I, II, III; TW cho Twilight; SW1, SW2, SW3 cho Star Wars phần 1, 2, 3. Người dùng được ký hiệu bằng các chữ cái A đến D.

---

## Slide 8: Mô hình cho hệ thống gợi ý

Đuôi dài (Long Tail)

- Gợi ý trong thế giới vật lý tương đối đơn giản.
  - Nhà sách thường chỉ trưng bày những cuốn sách phổ biến nhất.
  - Tờ báo thường chỉ in những bài mà họ tin rằng nhiều độc giả quan tâm nhất.
- Cửa hàng/tổ chức vật lý chủ yếu cung cấp các mục phổ biến ở phần đầu phân phối, còn nền tảng trực tuyến có thể cung cấp cả toàn bộ phần “đuôi dài” lẫn các mục phổ biến.

---

## Slide 9: Mô hình cho hệ thống gợi ý

Điền dữ liệu vào ma trận tiện ích: việc thu thập dữ liệu để xây dựng ma trận thường khó. Có hai cách tổng quát để xác định mức độ người dùng coi trọng/ưa thích một mục.

- Có thể yêu cầu người dùng trực tiếp đánh giá các mục.
  - Cách này có hạn chế vì nhiều người dùng không muốn phản hồi; dữ liệu thu được cũng có thể thiên lệch do chỉ đến từ những người sẵn lòng đánh giá.
- Có thể suy luận từ hành vi của người dùng.
  - Nếu người dùng mua sản phẩm trên Amazon, xem thông tin một mục, xem phim trên YouTube hoặc đọc một bài báo, ta có thể xem đó là tín hiệu cho thấy họ “thích” mục đó.

---

## Slide 10: Gợi ý dựa trên nội dung

---

## Slide 11: Gợi ý dựa trên nội dung

- Hệ thống dựa trên nội dung tập trung vào thuộc tính của các mục. Độ tương đồng giữa các mục được xác định bằng mức độ giống nhau của các thuộc tính đó.
- Ý tưởng chính:
  - Gợi ý cho người dùng `x` các mục tương tự những mục mà `x` từng đánh giá cao.
- Ví dụ:
  - Gợi ý phim.
  - Gợi ý phim có cùng diễn viên, đạo diễn, thể loại, …
  - Website, blog, tin tức.
  - Gợi ý các trang khác có nội dung “tương tự”.

---

## Slide 12: Gợi ý dựa trên nội dung

Hồ sơ mục (item profile) và sở thích

xây dựng → gợi ý

Red match 12 Circles Triangles

Hồ sơ người dùng

---

## Slide 13: Gợi ý dựa trên nội dung

Hồ sơ mục (Item Profile): tập các thông tin biểu diễn những đặc trưng quan trọng của một mục.

- Hồ sơ là một tập/vector đặc trưng.
  - Phim: tác giả, tiêu đề, diễn viên, đạo diễn, …
  - Văn bản: tập các từ “quan trọng” trong tài liệu.

- Chọn các đặc trưng quan trọng như thế nào?
  - Một heuristic phổ biến trong khai phá văn bản là TF-IDF.
  - (Tần suất từ × nghịch đảo tần suất tài liệu).

---

## Slide 14: Gợi ý dựa trên nội dung

Xác định đặc trưng của tài liệu

- Loại bỏ stop words (từ dừng).
- Tính điểm TF-IDF cho từng từ trong tài liệu.
- Chọn `n` từ có điểm TF-IDF cao nhất làm đặc trưng của tài liệu.
- Có thể đo độ tương đồng giữa hai tài liệu bằng một số thước đo tự nhiên:
  - Khoảng cách Jaccard.
  - Khoảng cách cosine.

---

## Slide 15: Gợi ý dựa trên nội dung

Thu thập đặc trưng của mục từ tag

- Có thể thu thập thông tin đặc trưng bằng cách cho phép người dùng gắn tag cho mục bằng các từ hoặc cụm từ mô tả.
- Hạn chế của tagging là nó chỉ hiệu quả khi người dùng chịu tạo tag và số tag đủ lớn để một vài tag sai không làm hệ thống bị thiên lệch đáng kể.

---

## Slide 16: Gợi ý dựa trên nội dung

Hồ sơ người dùng:

- Người dùng đã đánh giá các mục có hồ sơ `i1, …, in`.
- Cách đơn giản: lấy trung bình (có trọng số) của các hồ sơ mục đã được đánh giá.
- Biến thể: chuẩn hóa trọng số theo độ lệch so với mức đánh giá trung bình của người dùng.
- Có thể dùng các cách tổng hợp phức tạp hơn.

---

## Slide 17: Gợi ý dựa trên nội dung

Hồ sơ người dùng

M1 M2 M3 Fantasy Action Cartoon Drama Comedy

U1 7 4 10 M1 0 0 1 0 1

M2 0 0 0 1 0

M3 1 0 0 0 1

Hồ sơ người dùng

Fantasy Action Cartoon Drama Comedy

U1

---

## Slide 18: Gợi ý dựa trên nội dung

Hồ sơ người dùng U1 Fantasy Action Cartoon Drama Comedy

M1 7 M1 0 0 1 0 1

M2 4 M2 0 0 0 1 0

M3 10 M3 1 0 0 0 1

Fantasy Action Cartoon Drama Comedy

M1 0 0 7 0 7

M2 0 0 0 4 0

M3 10 0 0 0 10

Fantasy Action Cartoon Drama Comedy

18 Hồ sơ người dùng M1 10 0 7 4 17

---

## Slide 19: Gợi ý dựa trên nội dung

Gợi ý mục dựa trên nội dung. Heuristic dự đoán: dùng độ tương đồng cosine giữa hồ sơ người dùng và hồ sơ mục. Với hồ sơ người dùng `x` và hồ sơ mục `i`, ta ước lượng mức phù hợp.

---

## Slide 20: Gợi ý dựa trên nội dung

Gợi ý mục dựa trên nội dung. Heuristic dự đoán: độ tương đồng cosine giữa hồ sơ người dùng và hồ sơ mục.

- Với hồ sơ người dùng `x` và hồ sơ mục `i`, hãy ước lượng mức phù hợp.

Fantasy Action Cartoon Drama Comedy

M4 1 0 0 0 1

M5 0 1 0 1 0

Fantasy Action Cartoon Drama Comedy

M1 0.26 0 0.18 0.11 0.45

Fantasy Action Cartoon Drama Comedy

M1 10 0 7 4 17 20

---

## Slide 21: Gợi ý dựa trên nội dung

Ưu điểm của phương pháp dựa trên nội dung

- Không cần dữ liệu của người dùng khác; giảm vấn đề cold-start phía người dùng và độ thưa. + Có thể gợi ý cho người dùng có sở thích độc đáo. + Có thể gợi ý mục mới hoặc ít phổ biến, không gặp vấn đề “người đánh giá đầu tiên”. + Có thể giải thích gợi ý bằng cách chỉ ra các đặc trưng nội dung khiến mục được đề xuất.

---

## Slide 22: Gợi ý dựa trên nội dung

Nhược điểm của phương pháp dựa trên nội dung

- Khó tìm được đặc trưng phù hợp, ví dụ với ảnh, phim, âm nhạc. - Khó gợi ý cho người dùng mới vì chưa có hồ sơ người dùng. - Có nguy cơ chuyên biệt hóa quá mức: ít gợi ý mục nằm ngoài hồ sơ nội dung hiện tại dù người dùng có thể có nhiều sở thích. - Không tận dụng được đánh giá chất lượng từ người dùng khác.

---

## Slide 23: Lọc cộng tác

---

## Slide 24: Lọc cộng tác

Tìm những người dùng tương tự và gợi ý các mục họ ưa thích. Có hai dạng chính: lọc cộng tác user-user và item-item.

---

## Slide 25: Lọc cộng tác user-user

Xét người dùng `x`:

- Tìm tập `N` gồm những người dùng khác có đánh giá “tương tự” người dùng `x`.
- Ước lượng đánh giá của `x` dựa trên đánh giá của những người dùng trong `N`.

---

## Slide 26: Lọc cộng tác user-user

Tìm người dùng “tương tự”: biểu diễn mỗi người dùng bằng một hàng trong ma trận tiện ích. Hai người dùng được xem là tương tự nếu các vector của họ tương tự.

Thước đo tương đồng: Jaccard, cosine và hệ số tương quan Pearson.

---

## Slide 27: Lọc cộng tác user-user

```text
Gọi rx là vector điểm đánh giá của người dùng x               rx =[1,_,_,1,3]
                                                          ry =[1,_,2,2,_]
```

```text
Thước đo tương đồng
     Độ tương đồng Jaccard                         rx, ry dưới dạng tập hợp:
                                                           rx = {1, 4, 5}
                                                           ry = {1, 3, 4}
```

Vấn đề: bỏ qua giá trị thực tế của điểm đánh giá.

---

## Slide 28: Lọc cộng tác user-user

```text
Gọi rx là vector điểm đánh giá của người dùng x                              rx =[1,_,_,1,3]
                                                                         ry =[1,_,2,2,_]
```

```text
Thước đo tương đồng
    Độ tương đồng cosine                                           rx, ry dưới dạng các điểm:
                                                                            rx = {1, 0, 0, 1, 3}
                                                                            ry = {1, 0, 2, 2, 0}
```

Vấn đề: cách biểu diễn này có thể dẫn đến kết quả không trực quan.

---

## Slide 29: Lọc cộng tác user-user

Theo trực giác, ta mong muốn: `sim(A, B) > sim(A, C)`. Vậy `sim(A, B) = ?`, `sim(A, C) = ?`

---

## Slide 30: Lọc cộng tác user-user

Ma trận tiện ích được mean-centering: trừ mỗi giá trị cho trung bình của hàng tương ứng.

- `0`: nghĩa là không có thông tin.
- Giá trị âm: người dùng có xu hướng đánh giá trái ngược sẽ có vector theo hướng ngược nhau.

---

## Slide 31: Lọc cộng tác user-user

sim(A, B) = ? sim(A, C) = ?

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 32: Lọc cộng tác user-user

```text
Tìm người dùng tương tự bằng mean-centering trên các mục giao nhau
Mean-centering:
      rx = {1, 0, 0, 1, 3}
       ry = {1, 0, 2, 2, 0}
    Với mỗi người dùng x, tính trung bình các điểm đánh giá (bỏ qua giá trị thiếu)
         mean(rx) = (1+1+3) / 3 = 5/3
         mean(ry) = (1+2+2) / 3 = 5/3
     Trừ giá trị trung bình này khỏi từng điểm đánh giá (giữ nguyên giá trị thiếu)
          rx= { 2/3, 0, 0,   2/3, 4/3}
          ry= { -2/3, 0, 1/3, 1/3, 0  }
    Chỉ giữ các mục mà cả hai người dùng đều đã đánh giá
          rx= { 2/3, 2/3}
          ry= { -2/3, 1/3}
    Sau đó tính độ tương đồng cosine
```

---

## Slide 33: Lọc cộng tác user-user

```text
Tìm người dùng tương tự bằng mean-centering trên các mục giao nhau
Gọi rx là vector điểm đánh giá của người dùng x
Thước đo tương đồng
    Hệ số tương quan Pearson
          Sxy = tập các mục được cả người dùng x và y đánh giá
```

---

## Slide 34: Lọc cộng tác user-user

Dự đoán điểm đánh giá

- Gọi `r_x` là vector đánh giá của người dùng `x`.
- Gọi `N` là tập `k` người dùng giống `x` nhất và đã đánh giá mục `i`.
- Dự đoán cho mục `i` của người dùng `x`: lấy trung bình điểm mà `k` người dùng tương tự đã chấm cho `i`.

Có thể dự đoán điểm cho `i` bằng trung bình có trọng số của điểm từ `k` người dùng tương tự.

---

## Slide 35: Lọc cộng tác item-item

Với mục `i`, tìm các mục tương tự rồi ước lượng điểm của `i` dựa trên điểm của các mục đó. Có thể dùng cùng thước đo tương đồng và hàm dự đoán như mô hình user-user: điểm của `i` là trung bình có trọng số của điểm tôi đã chấm cho các mục khác, với trọng số là độ tương đồng với `i`.

`s_ij`: độ tương đồng giữa mục `i` và `j`; `r_xj`: điểm người dùng `x` chấm cho mục `j`; `N(i;x)`: tập các mục tương tự `i` mà `x` đã đánh giá.

---

## Slide 36: Item-Item CF (|N|=2)

người dùng 12 11 10 9 8 7 6 5 4 3 2 1

4 5 5 3 1 1

3 1 2 4 4 5 2

```text
           5    3    4         3         2    1         4    2    3    phim
           2             4             5         4    2         4
```

5 2 2 4 3 4 5

4 2 3 3 1 6

- Điểm chưa biết; thang điểm từ 1 đến 5.

---

## Slide 37: Item-Item CF (|N|=2)

người dùng 12 11 10 9 8 7 6 5 4 3 2 1

4 5 5 ? 3 1 1

3 1 2 4 4 5 2

```text
           5    3    4         3         2    1         4    2    3    phim
           2             4             5         4    2         4
```

5 2 2 4 3 4 5

4 2 3 3 1 6

- Ước lượng điểm người dùng 5 dành cho phim 1.

---

## Slide 38: Item-Item CF (|N|=2)

người dùng 12 11 10 9 8 7 6 5 4 3 2 1

2/5 7/5 7/5 ? -3/5 -13/5 1

2

2 0 1 0 -1 -2 1 -1 3 phim 4

5

7/5 -3/5 2/5 2/5 -8/5 6

```text
                                    Ở đây dùng tương quan Pearson làm độ tương đồng:       Chọn láng giềng:
                                             1) Trừ điểm trung bình mi khỏi mỗi phim i        Identify phim similar to
                                             2) Tính độ tương đồng cosine giữa các hàng
       phim 1 mà người dùng 5 đã đánh giá                                                                                   38
```

---

## Slide 39: Item-Item CF (|N|=2)

người dùng sim(1,m) 12 11 10 9 8 7 6 5 4 3 2 1

4 5 5 ? 3 1 1 1.00

3 1 2 4 4 5 2

```text
             5    3    4         3         2    1         4    2    3    0.658    phim
             2             4             5         4    2         4
```

5 2 2 4 3 4 5 39

4 2 3 3 1 6 0.768. Tính trọng số tương đồng: `s1,3=0.658`, `s1,6=0.768`.

---

## Slide 40: Item-Item CF (|N|=2)

người dùng 12 11 10 9 8 7 6 5 4 3 2 1

4 5 5 2.6 3 1 1 1.00

3 1 2 4 4 5 2

```text
           5    3    4         3         2    1        4    2    3     0.658    phim
           2             4             5         4    2         4
```

5 2 2 4 3 4 5

40 4 2 3 3 1 6 0.768

Dự đoán bằng trung bình có trọng số:

```text
                r1.5 = (0.658*2 + 0.768*3) / (0.658+0.768) = 2.54
```

---

## Slide 41: Lọc cộng tác

Trong thực tế, item-item thường hoạt động tốt hơn user-user. Lý do: mục/sản phẩm đơn giản hơn, còn người dùng có nhiều sở thích và phức tạp hơn các đối tượng.

---

## Slide 42: Lọc cộng tác

Ưu/nhược điểm của lọc cộng tác

- Áp dụng được cho mọi loại mục và không cần chọn đặc trưng. - Cold start: cần đủ người dùng trong hệ thống để tìm người tương tự. - Sparsity: ma trận user/rating thường rất thưa, khó tìm người dùng đã đánh giá cùng mục. - First rater: không thể gợi ý mục chưa từng được ai đánh giá, đặc biệt là mục mới hoặc hiếm. - Popularity bias: khó phục vụ người có sở thích độc đáo và thường thiên về mục phổ biến.

---

## Slide 43: Phương pháp lai

- Xây dựng từ hai bộ gợi ý khác nhau trở lên rồi kết hợp các dự đoán.
  - Có thể kết hợp bằng mô hình tuyến tính.

- Kết hợp phương pháp dựa trên nội dung với lọc cộng tác.
  - Dùng hồ sơ mục để xử lý bài toán mục mới.
  - Dùng thông tin nhân khẩu học để xử lý bài toán người dùng mới.

---

## Slide 44: Nhận xét và mẹo thực hành

- Đánh giá; thước đo lỗi; độ phức tạp / tốc độ.

---

## Slide 45: Đánh giá

phim

1 3 4

3 5 5

4 5 5

3 người dùng 3

2 2 2

5

2 1 1

3 3

---

## Slide 46: Đánh giá

phim

1 3 4

3 5 5

4 5 5

3 người dùng 3

```text
                     2                ?           ?
                                                ?          Tập dữ liệu kiểm thử
```

2 1 ?

3 ?

---

## Slide 47: Đánh giá các dự đoán

So sánh dự đoán với các điểm đánh giá đã biết. Có thể dùng RMSE (căn bậc hai sai số bình phương trung bình) hoặc Precision@10: tỷ lệ mục liên quan xuất hiện trong top 10.

---

## Slide 48: Vấn đề của các thước đo lỗi

- Chỉ tập trung hẹp vào độ chính xác đôi khi không phản ánh đúng mục tiêu thực tế.
  - Độ đa dạng của dự đoán.
  - Ngữ cảnh của dự đoán.
  - Thứ tự của các dự đoán.
- Trong thực tế, nhiều khi ta chỉ quan tâm đến việc dự đoán đúng các mức đánh giá cao:
  - RMSE có thể phạt một phương pháp dự đoán rất tốt các điểm cao nhưng kém ở các điểm còn lại.

---

## Slide 49: Độ phức tạp của lọc cộng tác

- Có thể quá tốn chi phí nếu tính trực tiếp ở thời điểm phục vụ (runtime).
- Có thể tận dụng các kỹ thuật đã học:
  - Tìm láng giềng gần trong không gian nhiều chiều (LSH).
  - Phân cụm.
  - Giảm chiều dữ liệu.

---

## Slide 50: Mẹo: Bổ sung dữ liệu

- Tận dụng toàn bộ dữ liệu.
  - Đừng cố giảm kích thước dữ liệu chỉ để các thuật toán phức tạp chạy được.
  - Phương pháp đơn giản trên dữ liệu lớn thường cho kết quả tốt.
- Bổ sung thêm dữ liệu.
  - Ví dụ: bổ sung dữ liệu thể loại từ IMDB.

---
