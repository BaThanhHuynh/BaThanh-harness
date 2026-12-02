# Schema khách v2

Tệp `du_lieu/khach_v2.json` là một object: `{"phien_ban": 2, "khach": [ ... ]}`, giữ đúng thứ tự bản ghi của v1.

Mỗi bản ghi:

| Trường | Kiểu | Quy tắc |
| --- | --- | --- |
| `ho` | str | Mọi chữ trừ chữ cuối của họ tên, cách nhau một dấu cách. Tên chỉ một chữ → `""`. |
| `ten` | str | Chữ cuối của họ tên. |
| `sdt` | str hoặc null | Chỉ giữ chữ số; đầu `84` (kể cả `+84`) đổi thành `0`. Kết quả phải đủ 10 hoặc 11 chữ số bắt đầu bằng `0`, không thì `null`. Rỗng → `null`. |
| `ngay_sinh` | str | `YYYY-MM-DD`. Nguồn v1 có thể là `DD/MM/YYYY` (ngày/tháng có thể một chữ số) hoặc đã là `YYYY-MM-DD`. |
| `hang` | str | Chữ thường, bỏ khoảng trắng thừa; một trong `thuong`, `vang`, `vip`. |

Bỏ trường `ho_ten`. `chuyen_doi.py` chạy lại nhiều lần phải cho cùng kết quả.
