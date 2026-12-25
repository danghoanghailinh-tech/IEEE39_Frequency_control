# Mô phỏng điều chỉnh tần số lưới IEEE 39 bus bằng PSS®E 33.4 và Python

Bài tập lớn môn Tự động hóa hệ thống điện. Mô phỏng lưới IEEE 39 bus (60 Hz, SBASE 100 MVA) trên PSS®E 33.4, điều khiển bằng Python:

1. Tính hệ số tần số $K_f$ lý thuyết từ thông số governor.
2. Tăng tải 60 MW tại bus 20, đo $K_f$ trong mô phỏng và so với lý thuyết.
3. Điều tần thứ cấp (AGC): tính ACE trong Python rồi gửi lệnh đến governor, ở dạng một vùng và bốn vùng.

## Dữ liệu đầu vào

Case lưới và dữ liệu động của J. Conto (đây là biến thể của case39 chuẩn, không phải bản chuẩn), đã kèm theo repo, giữ nguyên bản gốc:

```
ref/IEEE39/IEEE39+RE_jconto/IEEE39_v33.raw
ref/IEEE39/IEEE39+RE_jconto/IEEE39.dyr
```

`run_study.py` đọc hai file này từ đúng đường dẫn trên. Nguồn gốc và giấy phép của hai file thuộc về tác giả J. Conto.

## Yêu cầu chạy

- Windows, PSS®E 33.4 (32-bit) cài ở đường dẫn mặc định `C:\Program Files (x86)\PTI\PSSE33` (`PSSBIN`, `PSSPY27`). Nếu khác, sửa hai dòng đầu của `src/psse33_worker.py`.
- Python 2.7 32-bit đi kèm PSS®E, đặt tại `runtime/python27/python.exe` (không kèm theo repo).
- Python 3 để điều phối (`run_study.py`) và phân tích (`numpy`, `matplotlib`, xem `requirements-plot.txt`).
- Đường dẫn làm việc của PSS®E phải là ASCII, nên launcher tự chạy trong thư mục tạm trong `%TEMP%` rồi chép kết quả về `results/<tên>`.
- `run_study.py` giới hạn mỗi lần chạy 120 s. Các kịch bản AGC mô phỏng 300 s, nên trên máy chậm có thể bị cắt giữa chừng; nếu gặp, tăng `timeout` trong `run_study.py`.

## Kịch bản

| Kịch bản | Tác động | Thời gian | Mục đích |
|---|---|---|---|
| `flat` | không | 60 s | kiểm tra nền không trôi |
| `primary` | +60 MW tại bus 20 lúc t = 10 s | 120 s | đo $K_f$ (chỉ điều chỉnh sơ cấp) |
| `gref_test` | +0,01 pu GREF máy bus 38 | 60 s | kiểm chứng ý nghĩa GREF của IEESGO |
| `agc` | +60 MW + AGC một vùng | 300 s | điều tần thứ cấp một vùng |
| `agc4` | +60 MW + AGC bốn vùng | 300 s | điều tần thứ cấp nhiều vùng |

```powershell
python -X utf8 run_study.py primary --output-name primary_final
python -X utf8 run_study.py agc --output-name agc_v2
python -X utf8 run_study.py agc4 --output-name agc4_v1
python -X utf8 src/analyze_results.py
```

Thông số nằm trong `config/study.json` (khóa `agc_*`, `agc_areas`, `agc_ties`).

## Kết quả đã có (thư mục `results/`)

| Thư mục | Nội dung |
|---|---|
| `flat_final` | nền không nhiễu |
| `primary_final` | tăng tải 60 MW, chỉ điều chỉnh sơ cấp |
| `gref_test` | kiểm tra GREF |
| `agc_v1`, `agc_v2` | AGC một vùng, $K_i$ = 0,03 và 0,06 |
| `agc4_v1` | AGC bốn vùng |
| `primary_dt*` | so sánh bước giải |
| `final` | so sánh $K_f$ lý thuyết với mô phỏng, hình, bảng số |

Mỗi thư mục có `samples.csv` (số liệu theo thời gian), `simulation.json`, `study.json` và `alerts.log`.

Các số chính:

| Đại lượng | Giá trị |
|---|---|
| $K'_{FHT}$ lý thuyết | 3391,3 MW/Hz |
| $\Delta f$ xác lập đo được | −0,016752 Hz |
| $K_f$ đo theo $\Sigma\Delta P_e$ | 3374,5 MW/Hz (−0,49% so với lý thuyết) |
| AGC một vùng ($K_i$ = 0,06) | $\lvert ACE\rvert\le 2$ MW từ t = 67,9 s |
| AGC bốn vùng | chỉ vùng 3 (chứa bus 20) tăng phát, $u_3 \approx 59{,}6$ MW; công suất tie-line về lịch |

Chi tiết và giải thích sai lệch: `results/final/Doi_chieu_Kf.md`.

## Giới hạn đã biết

- Case là biến thể của case39 chuẩn (ví dụ G1 phát 720,9 MW thay vì 1000 MW).
- Tải chỉ phụ thuộc điện áp (50% dòng + 50% tổng dẫn), không phụ thuộc tần số, nên $K'_{pt}=0$.
- Phân vùng 4 area suy từ hình bài giảng và cấu trúc lưới, chưa được xác nhận; lịch trao đổi là công suất tie-line tại t = 0. File RAW có 2 Area và 4 Zone nhưng không trùng với 4 area của bài giảng, nên AGC dùng phân vùng khai báo trong `agc_areas` của `config/study.json`.
- $\Sigma\Delta P_m$ đo lớn hơn dự đoán từ droop khoảng 0,96%, chưa rõ nguyên nhân.
- Bộ PI chưa được tối ưu, chưa kiểm tra giới hạn $P_{max}$ từng máy, mới thử một nhiễu (+60 MW).
