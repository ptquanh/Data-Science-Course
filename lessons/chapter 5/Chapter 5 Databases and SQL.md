# Chương 5: Cơ sở dữ liệu và SQL

> Nguồn: `Chapter 5 Databases and SQL.pdf`  
> Số trang/slide: 46

---

## Slide 1: Chương 5: Cơ sở dữ liệu và SQL

---

## Slide 2: Nội dung chính

- Kiến thức cơ bản
  - Truy vấn
  - Truy vấn con
- Nội dung nâng cao
  - Tối ưu truy vấn
  - NOSQL

---

## Slide 3: Kiến thức cơ bản

---

## Slide 4: Cơ sở dữ liệu là gì?

- Cơ sở dữ liệu (Database):
  - Một tập hợp các dữ liệu có liên quan với nhau.
- Dữ liệu (Data):
  - Các sự kiện/thông tin đã biết có thể được ghi lại và mang một ý nghĩa ngầm định.
- Hệ quản trị cơ sở dữ liệu (DBMS):
  - Gói phần mềm/hệ thống hỗ trợ việc tạo lập và duy trì cơ sở dữ liệu trên máy tính.
- Hệ thống cơ sở dữ liệu:
  - Bao gồm phần mềm DBMS cùng với chính dữ liệu; đôi khi còn gồm cả chương trình ứng dụng và các giao diện.

---

## Slide 5: Ngôn ngữ định nghĩa dữ liệu (DDL)

- Ký pháp đặc tả dùng để định nghĩa lược đồ cơ sở dữ liệu. Ví dụ: create table instructor ( ID char(5), name varchar(20), dept_name varchar(20), salary numeric(8,2))
- Trình biên dịch DDL tạo ra một tập mẫu bảng và lưu chúng trong từ điển dữ liệu.
- Từ điển dữ liệu chứa metadata (tức dữ liệu mô tả dữ liệu).
  - Lược đồ cơ sở dữ liệu
  - Các ràng buộc toàn vẹn

  - Khóa chính (ID xác định duy nhất mỗi giảng viên)
  - Phân quyền

  - Ai được phép truy cập dữ liệu nào

---

## Slide 6: Ngôn ngữ thao tác dữ liệu (DML)

- Ngôn ngữ dùng để truy cập và cập nhật dữ liệu được tổ chức theo mô hình dữ liệu phù hợp.
  - DML cũng thường được gọi là ngôn ngữ truy vấn.

- Về cơ bản có hai loại ngôn ngữ thao tác dữ liệu.
  - DML thủ tục: người dùng phải chỉ ra cần dữ liệu gì và cách lấy dữ liệu đó.

  - DML khai báo: người dùng chỉ cần chỉ ra cần dữ liệu gì mà không phải mô tả cách lấy dữ liệu.

- DML khai báo thường dễ học và dễ sử dụng hơn DML thủ tục.
- DML khai báo còn được gọi là DML phi thủ tục.
- Phần của DML liên quan đến việc truy xuất thông tin được gọi là ngôn ngữ truy vấn.

---

## Slide 7: Ngôn ngữ truy vấn có cấu trúc (SQL)

- Một truy vấn SQL nhận đầu vào là một hoặc nhiều bảng và luôn trả về một bảng duy nhất.

- Ví dụ: tìm tất cả giảng viên thuộc khoa Khoa học Máy tính.

```sql
     select name
    from instructor
    where dept_name = 'Comp. Sci.'
```

- Chương trình ứng dụng thường truy cập cơ sở dữ liệu theo một trong các cách sau:
  - Dùng phần mở rộng ngôn ngữ để nhúng SQL.

  - Dùng giao diện lập trình ứng dụng (ví dụ ODBC/JDBC) để gửi truy vấn SQL đến cơ sở dữ liệu.

---

## Slide 8: Câu lệnh tạo bảng

- Một quan hệ trong SQL được định nghĩa bằng lệnh `create table`:

```sql
      create table r
            (A1 D1, A2 D2, ..., An Dn,
                (integrity-constraint1),
                        ...,
               (integrity-constraintk))
```

- `r` là tên của quan hệ.
- Mỗi `Ai` là tên một thuộc tính trong lược đồ của quan hệ `r`.
- `Di` là kiểu dữ liệu của các giá trị thuộc miền của thuộc tính `Ai`.
- Ví dụ:

```sql
       create table instructor (
                  ID          char(5),
                 name      varchar(20),
                   dept_name varchar(20),
                      salary      numeric(8,2))
```

---

## Slide 9: Ràng buộc toàn vẹn khi tạo bảng

- Các loại ràng buộc toàn vẹn:
  - primary key (A1, ..., An )
  - foreign key (Am, ..., An ) references r
  - not null
- SQL ngăn mọi thao tác cập nhật cơ sở dữ liệu nếu thao tác đó vi phạm ràng buộc toàn vẹn.
- Ví dụ:

```sql
     create table instructor (
          ID          char(5),
          name      varchar(20) not null,
           dept_name varchar(20),
             salary      numeric(8,2),
           primary key (ID),
             foreign key (dept_name) references department);
```

---

## Slide 10: Slide 10

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 11: Một số định nghĩa quan hệ khác

- create table student ( ID varchar(5), name varchar(20) not null, dept_name varchar(20), tot_cred numeric(3,0), primary key (ID), foreign key (dept_name) references department);

- create table takes ( ID varchar(5), course_id varchar(8), sec_id varchar(8), semester varchar(6), year numeric(4,0), grade varchar(2), primary key (ID, course_id, sec_id, semester, year) , foreign key (ID) references student, foreign key (course_id, sec_id, semester, year) references section);

---

## Slide 12: Thay đổi cơ sở dữ liệu

- Xóa các bộ (tuple) khỏi một quan hệ.

- Chèn các bộ mới vào một quan hệ.

- Cập nhật giá trị trong một số bộ của một quan hệ.

---

## Slide 13: Xóa dữ liệu

- Xóa tất cả giảng viên.

```sql
     delete from instructor
```

- Xóa tất cả giảng viên thuộc khoa Tài chính.

```sql
                delete from instructor
             where dept_name= 'Finance’;
```

- Xóa các bộ trong quan hệ `instructor` ứng với những giảng viên thuộc khoa nằm trong tòa nhà Watson.

```sql
                delete from instructor
             where dept_name in (select dept_name
                              from department
                              where building = 'Watson');
```

---

## Slide 14: Slide 14

> **Hình/biểu đồ:** Slide này chứa nội dung trực quan trong PDF gốc.

---

## Slide 15: Xóa dữ liệu (tiếp)

- Xóa tất cả giảng viên có lương thấp hơn mức lương trung bình của giảng viên.

```sql
     delete from instructor
    where salary < (select avg (salary)
                 from instructor);
```

- Cách SQL xử lý:

1. Trước tiên, tính `avg(salary)` và xác định tất cả các bộ cần xóa.

2. Sau đó xóa các bộ đã tìm được (không tính lại trung bình và không kiểm tra lại các bộ).

---

## Slide 16: Chèn dữ liệu

- Thêm một bộ mới vào bảng `course`.

```sql
        insert into course
           values ('CS-437', 'Database Systems', 'Comp. Sci.', 4);
```

- Hoặc tương đương:

```sql
       insert into course (course_id, title, dept_name, credits)
           values ('CS-437', 'Database Systems', 'Comp. Sci.', 4);
```

- Thêm một bộ mới vào bảng `student` với `tot_creds` được đặt là `null`.

```sql
        insert into student
           values ('3003', 'Green', 'Finance', null);
```

---

## Slide 17: Chèn dữ liệu (tiếp)

- Chuyển mỗi sinh viên khoa Âm nhạc đã tích lũy hơn 144 tín chỉ thành giảng viên khoa Âm nhạc với mức lương 18.000 USD.

```sql
     insert into instructor
           select ID, name, dept_name, 18000
        from  student
        where  dept_name = 'Music' and total_cred > 144;
```

- Câu lệnh `select-from-where` được đánh giá hoàn toàn trước khi bất kỳ kết quả nào được chèn vào quan hệ.

Nếu không, các truy vấn như

```sql
     insert into table1 select * from table1
```

sẽ gây ra vấn đề.

---

## Slide 18: Cập nhật dữ liệu

- Tăng 5% lương cho tất cả giảng viên.

```sql
             update instructor
                   set salary = salary * 1.05
```

- Tăng 5% lương cho các giảng viên có mức lương dưới 70.000.

```sql
            update instructor
                 set salary = salary * 1.05
             where salary < 70000;
```

- Tăng 5% lương cho các giảng viên có mức lương thấp hơn trung bình.

```sql
             update instructor
                  set salary = salary * 1.05
             where salary < (select avg (salary) from instructor);
```

---

## Slide 19: Cập nhật dữ liệu (tiếp)

- Tăng 3% lương cho giảng viên có lương trên 100.000 USD và tăng 5% cho những người còn lại.
  - Có thể viết hai câu lệnh `update`:

```sql
             update instructor
                   set salary = salary * 1.03
              where salary > 100000;
             update instructor
                   set salary = salary * 1.05
               where salary <= 100000;
```

- Thứ tự thực thi là quan trọng.

- Có thể thực hiện tốt hơn bằng câu lệnh `case` (slide tiếp theo).

---

## Slide 20: Cấu trúc truy vấn cơ bản

- Một truy vấn SQL điển hình có dạng:

```sql
      select A1, A2, ..., An
    from r1, r2, ..., rm
    where P
```

- `Ai` biểu diễn một thuộc tính.
- `Ri` biểu diễn một quan hệ.
- `P` là một vị từ (predicate).

- Kết quả của một truy vấn SQL là một quan hệ.

---

## Slide 21: Mệnh đề select

- Mệnh đề `select` liệt kê các thuộc tính cần xuất hiện trong kết quả truy vấn.
  - Tương ứng với phép chiếu trong đại số quan hệ.

- Ví dụ: tìm tên của tất cả giảng viên:

```sql
           select name
        from instructor
```

- Lưu ý: tên trong SQL không phân biệt chữ hoa/chữ thường.
  - Ví dụ: `Name ≡ NAME ≡ name`.

  - Một số tài liệu dùng chữ hoa cho các từ khóa mà tài liệu này in đậm.

---

## Slide 22: Mệnh đề select (tiếp)

- SQL cho phép giá trị trùng lặp trong quan hệ cũng như trong kết quả truy vấn.

```sql
     select dept_name
    from instructor
```

- Để loại bỏ giá trị trùng lặp, thêm từ khóa `distinct` sau `select`.

- Tìm tên khoa của tất cả giảng viên và loại bỏ các giá trị trùng lặp.

```sql
      select distinct dept_name
    from instructor
```

- Từ khóa `all` chỉ rõ rằng các giá trị trùng lặp không bị loại bỏ.

```sql
      select all dept_name
    from instructor
```

---

## Slide 23: Mệnh đề select (tiếp)

- Dấu `*` trong mệnh đề `select` có nghĩa là “tất cả thuộc tính”.

```sql
            select *
         from instructor
```

- Một biểu thức trong `select` có thể là hằng (literal) mà không cần mệnh đề `from`.

```sql
            select '437'
```

- Kết quả là bảng có một cột và một hàng duy nhất với giá trị `437`.
- Có thể đặt tên cho cột bằng:

```sql
                   select '437' as FOO
```

- Một biểu thức cũng có thể là hằng đi kèm mệnh đề `from`.

```sql
            select 'A'
         from instructor
```

- Kết quả là bảng có một cột và N hàng (N là số bộ trong bảng `instructor`), mỗi hàng có giá trị `A`.

---

## Slide 24: Mệnh đề select (tiếp)

- Mệnh đề `select` có thể chứa biểu thức số học dùng các phép `+`, `-`, `*`, `/` trên hằng hoặc thuộc tính của các bộ.
  - Truy vấn:

```sql
                     select ID, name, salary/12
               from instructor
       sẽ trả về một quan hệ giống quan hệ instructor, ngoại trừ giá trị
         của thuộc tính salary được chia cho 12.
```

- Có thể đổi tên `salary/12` bằng mệnh đề `as`:

```sql
              select ID, name, salary/12 as monthly_salary
```

---

## Slide 25: Mệnh đề where

- Mệnh đề `where` chỉ ra các điều kiện mà kết quả phải thỏa mãn.
  - Tương ứng với vị từ chọn trong đại số quan hệ.

- Tìm tất cả giảng viên thuộc khoa Khoa học Máy tính.

```sql
      select name
     from instructor
     where dept_name = 'Comp. Sci.'
```

- SQL cho phép dùng các phép logic `and`, `or`, `not`.

- Toán hạng của các phép logic có thể là biểu thức dùng các toán tử so sánh `<`, `<=`, `>`, `>=`, `=`, `<>`.

- Phép so sánh có thể áp dụng lên kết quả của biểu thức số học.

- Tìm tất cả giảng viên khoa Khoa học Máy tính có lương lớn hơn 70.000.

```sql
          select name
        from instructor
        where dept_name = 'Comp. Sci.' and salary > 70000
```

---

## Slide 26: Mệnh đề from

- Mệnh đề `from` liệt kê các quan hệ tham gia truy vấn.
  - Tương ứng với phép tích Descartes trong đại số quan hệ.

- Tìm tích Descartes `instructor × teaches`.

```sql
           select *
        from instructor, teaches
```

- Sinh ra mọi cặp `instructor–teaches` có thể, kèm tất cả thuộc tính từ cả hai quan hệ.

- Với các thuộc tính chung (ví dụ `ID`), thuộc tính trong bảng kết quả được phân biệt bằng tên quan hệ (ví dụ `instructor.ID`).

- Tích Descartes ít hữu ích khi dùng trực tiếp nhưng rất hữu ích khi kết hợp với điều kiện `where` (phép chọn trong đại số quan hệ).

---

## Slide 27: Ví dụ

- Tìm tên các giảng viên đã dạy ít nhất một môn và `course_id` tương ứng.
  - select name, course_id

```sql
       from instructor , teaches
       where instructor.ID = teaches.ID
```

- Tìm tên các giảng viên khoa Nghệ thuật đã dạy ít nhất một môn và `course_id` tương ứng.
  - select name, course_id

```sql
       from instructor , teaches
       where instructor.ID = teaches.ID
            and instructor. dept_name = 'Art'
```

---

## Slide 28: Phép đổi tên

- SQL cho phép đổi tên quan hệ và thuộc tính bằng mệnh đề `as`:

`old-name as new-name`

- Mệnh đề `as` có thể xuất hiện trong cả `select` và `from`.
  - select name, course_id

```sql
        from instructor as I , teaches as T
        where I.ID = T.ID
```

- Tìm tên các giảng viên có lương cao hơn ít nhất một giảng viên trong khoa Khoa học Máy tính.
  - select distinct T.name

```sql
       from instructor as T, instructor as S
       where T.salary > S.salary and S.dept_name = 'Comp. Sci.’
```

- Từ khóa `as` là tùy chọn và có thể lược bỏ: `instructor as T ≡ instructor T`.

---

## Slide 29: Sắp xếp thứ tự hiển thị các bộ

- Liệt kê tên tất cả giảng viên theo thứ tự bảng chữ cái.

```sql
     select dept_name, name
     from   instructor
     order by name desc
```

- Có thể dùng `desc` cho thứ tự giảm dần hoặc `asc` cho tăng dần trên từng thuộc tính; mặc định là tăng dần.
  - Ví dụ: `order by name desc`.

- Có thể sắp xếp theo nhiều thuộc tính.
  - Ví dụ: `order by dept_name, name`.

```sql
     select dept_name, name
     from   instructor
     order by dept_name, name
```

---

## Slide 30: Các vị từ trong mệnh đề where

- SQL có toán tử so sánh `between`.
- Ví dụ: tìm tên các giảng viên có lương từ 90.000 đến 100.000 USD (tức ≥ 90.000 và ≤ 100.000).
  - select name

```sql
       from instructor
       where salary between 90000 and 100000
```

- select name

```sql
         from instructor
         where salary <= 100000 and salary >= 90000
```

- So sánh bộ (tuple).
  - select name, course_id

```sql
       from instructor, teaches
       where (instructor.ID, dept_name) = (teaches.ID, 'Biology');
```

- select name, course_id

```sql
         from instructor, teaches
         where instructor.ID = teaches.ID and dept_name= 'Biology');
```

---

## Slide 31: Các hàm tổng hợp

- Các hàm này thao tác trên tập đa trị của một cột trong quan hệ và trả về một giá trị.

`avg`: giá trị trung bình; `min`: nhỏ nhất; `max`: lớn nhất; `sum`: tổng; `count`: số lượng giá trị.

---

## Slide 32: Ví dụ về hàm tổng hợp

- Tìm mức lương trung bình của giảng viên khoa Khoa học Máy tính.
  - select avg (salary)

```sql
       from instructor
       where dept_name= 'Comp. Sci.';
```

- Tìm tổng số giảng viên dạy một môn trong học kỳ Xuân năm 2018.
  - select count (distinct ID)

```sql
       from teaches
       where semester = 'Spring' and year = 2018;
```

- Tìm số bộ trong quan hệ `course`.
  - select count (\*)

```text
       from course;
```

---

## Slide 33: Hàm tổng hợp – Group By

- Tìm mức lương trung bình của giảng viên trong từng khoa.
  - select dept_name, avg (salary) as avg_salary

```text
       from instructor
       group by dept_name;
```

---

## Slide 34: Tổng hợp dữ liệu (tiếp)

- Các thuộc tính trong `select` nhưng không nằm trong hàm tổng hợp phải xuất hiện trong danh sách `group by`.
  - `/* truy vấn sai */`

```sql
         select dept_name, ID, avg (salary)
       from instructor
       group by dept_name;
```

---

## Slide 35: Hàm tổng hợp – mệnh đề Having

- Tìm tên và mức lương trung bình của các khoa có mức lương trung bình lớn hơn 42.000.

```sql
           select dept_name, avg (salary) as avg_salary
        from instructor
        group by dept_name
         having avg (salary) > 42000;
```

- Lưu ý:
  - Các vị từ trong `having` được áp dụng sau khi hình thành các nhóm.

  - Các vị từ trong `where` được áp dụng trước khi hình thành các nhóm.

---

## Slide 36: Truy vấn con lồng nhau

- SQL hỗ trợ lồng truy vấn con. Truy vấn con là một biểu thức `select-from-where` nằm bên trong một truy vấn khác.
- Có thể lồng trong truy vấn SQL sau:

```sql
      select A1, A2, ..., An
     from r1, r2, ..., rm
     where P
```

theo các cách sau:

- Mệnh đề `from`: `ri` có thể được thay bằng bất kỳ truy vấn con hợp lệ nào.
- Mệnh đề `where`: `P` có thể được thay bằng biểu thức có dạng:

B <operation> (subquery)

`B` là một thuộc tính và `<operation>` là phép toán sẽ được định nghĩa sau.

- Mệnh đề `select`: `Ai` có thể được thay bằng một truy vấn con sinh ra đúng một giá trị.

---

## Slide 37: Kiểm tra quan hệ rỗng

- Cấu trúc `exists` trả về `true` nếu truy vấn con đối số không rỗng.
  - exists r ⇔ r ≠ Ø

  - not exists r ⇔ r = Ø

---

## Slide 38: Sử dụng mệnh đề exists

- Một cách khác để biểu diễn truy vấn: “Tìm các môn được dạy ở cả học kỳ Thu 2017 và học kỳ Xuân 2018”.
- exists r ⇔ r ≠ Ø
- not exists r ⇔ r = Ø

```sql
      select course_id
     from section as S
     where semester = 'Fall' and year = 2017 and
              exists (select *
                 from section as T
                 where semester = 'Spring' and year= 2018
                      and S.course_id = T.course_id);
```

- Tên tương quan (correlation name): biến `S` trong truy vấn ngoài.
- Truy vấn con tương quan: truy vấn bên trong.

---

## Slide 39: Sử dụng mệnh đề not exists

- Tìm tất cả sinh viên đã học mọi môn do khoa Sinh học cung cấp.

```sql
             select distinct S.ID, S.name
         from student as S
          where not exists ( (select course_id
                         from course
                         where dept_name = 'Biology')
                            except
                                   (select T.course_id
                          from takes as T
                          where S.ID = T.ID));
```

- Truy vấn con thứ nhất liệt kê tất cả các môn do khoa Sinh học cung cấp.
- Truy vấn con thứ hai liệt kê tất cả các môn mà một sinh viên cụ thể đã học.

- Lưu ý: `X – Y = Ø ⇔ X ⊆ Y`.
- Lưu ý: không thể viết truy vấn này bằng `= all` và các biến thể của nó.

---

## Slide 40: Truy vấn con trong mệnh đề From

- SQL cho phép dùng một biểu thức truy vấn con trong mệnh đề `from`.

- Tìm mức lương trung bình của giảng viên trong các khoa có mức lương trung bình lớn hơn 42.000 USD.

```sql
          select dept_name, avg_salary
        from ( select dept_name, avg (salary) as avg_salary
              from instructor
              group by dept_name)
         where avg_salary > 42000;
```

- Lưu ý rằng không cần dùng mệnh đề `having`.

- Một cách khác để viết truy vấn trên:

```sql
          select dept_name, avg_salary
        from ( select dept_name, avg (salary)
              from instructor
              group by dept_name)
               as dept_avg (dept_name, avg_salary)
       where avg_salary > 42000;
```

---

## Slide 41: Truy vấn con vô hướng

- Truy vấn con vô hướng được dùng tại vị trí chỉ mong đợi một giá trị duy nhất.
- Liệt kê tất cả các khoa cùng số lượng giảng viên của từng khoa.

```sql
    select dept_name,
               ( select count(*)
           from instructor
           where department.dept_name = instructor.dept_name)
           as num_instructors
   from department;
```

- Sẽ phát sinh lỗi khi chạy nếu truy vấn con trả về nhiều hơn một bộ kết quả.

---

## Slide 42: Nội dung nâng cao

---

## Slide 43: NOSQL

- Các đặc trưng của NoSQL liên quan đến cơ sở dữ liệu phân tán và hệ thống phân tán.
  - Hệ thống NoSQL nhấn mạnh tính sẵn sàng cao, vì vậy sao chép dữ liệu là đặc tính vốn có của nhiều hệ thống.
  - Khả năng mở rộng là đặc trưng quan trọng khác vì dữ liệu của nhiều ứng dụng NoSQL thường tăng liên tục về dung lượng.
  - Hiệu năng cao cũng là một yêu cầu quan trọng.
- Các đặc trưng của NoSQL liên quan đến mô hình dữ liệu và ngôn ngữ truy vấn.
  - Không bắt buộc lược đồ: cho phép dữ liệu bán cấu trúc và tự mô tả.
  - Ngôn ngữ truy vấn ít mạnh hơn:
  - Hệ thống NoSQL thường cung cấp một tập hàm và thao tác CRUD (Create, Read, Update, Delete).

```sql
                  Delete)
```

- Quản lý phiên bản: một số hệ thống NoSQL lưu nhiều phiên bản của phần tử dữ liệu kèm dấu thời gian tạo phiên bản.

---

## Slide 44: NOSQL

Hệ thống NoSQL thường được chia thành bốn nhóm chính, bên cạnh một số nhóm bổ sung cho các loại hệ thống khác.

- NoSQL hướng tài liệu: lưu dữ liệu dưới dạng tài liệu bằng các định dạng phổ biến như JSON.
- Kho khóa–giá trị NoSQL: dùng mô hình dữ liệu đơn giản, truy cập nhanh từ khóa đến giá trị tương ứng.
- NoSQL hướng cột/cột rộng: chia bảng theo cột thành các họ cột, mỗi họ cột được lưu trong các tệp riêng.

---

## Slide 45: NOSQL

Hệ thống NoSQL thường được chia thành bốn nhóm chính, bên cạnh một số nhóm bổ sung cho các loại hệ thống khác.

- NoSQL hướng đồ thị: dữ liệu được biểu diễn dưới dạng đồ thị; các nút liên quan được tìm bằng cách duyệt các cạnh theo biểu thức đường đi.
- NoSQL lai: kết hợp đặc trưng của từ hai nhóm trở lên trong bốn nhóm chính.
- Cơ sở dữ liệu đối tượng: lưu bền vững các đối tượng trong bộ nhớ thứ cấp và cho phép nhiều chương trình/ứng dụng dùng chung các đối tượng này.
- Cơ sở dữ liệu XML: dữ liệu bán cấu trúc.

---

## Slide 46: NOSQL

Ví dụ về các hệ thống NoSQL:

- BigTable
  - Hệ thống NoSQL độc quyền của Google.
  - Kho dữ liệu hướng cột/cột rộng.
- DynamoDB (Amazon)
  - Kho dữ liệu khóa–giá trị.
- Cassandra (Facebook)
  - Kết hợp các khái niệm từ kho khóa–giá trị và hệ thống hướng cột.
- MongoDB and CouchDB
  - Kho tài liệu.
- Neo4J and GraphBase
  - Hệ thống NoSQL hướng đồ thị.
- OrientDB
  - Kết hợp nhiều khái niệm.
- Các hệ cơ sở dữ liệu được phân loại theo mô hình đối tượng.
  - Hoặc theo mô hình XML nguyên bản.

---
