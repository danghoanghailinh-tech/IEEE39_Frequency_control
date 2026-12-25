# Đối chiếu Kf lý thuyết và mô phỏng (điều chỉnh sơ cấp, IEEE39)

Nguồn số liệu: `results/primary_final/` (tăng tải), `results/flat_final/` (nền không nhiễu), `results/final/metrics.json`. Case: `IEEE39_v33.raw` của J. Conto, giữ nguyên (biến thể so với case39 chuẩn, xem CLAUDE.md). Mô hình tải: CONL 50% dòng không đổi + 50% tổng dẫn không đổi, không có thành phần phụ thuộc tần số.

## 1. Kịch bản

- Tăng thêm thành phần công suất tác dụng không đổi **60 MW** tại **bus 20**, thời điểm $t=10\ \text{s}$.
- Mô phỏng đến $120\ \text{s}$, bước giải $0{,}0005\ \text{s}$, lấy mẫu $0{,}1\ \text{s}$. Chưa có điều chỉnh thứ cấp.
- $f_0=60\ \text{Hz}$, $S_{base}=100\ \text{MVA}$.

## 2. Kf lý thuyết

Đặc tính tĩnh máy phát (IEESGO, $K_1=20$, $R=1/K_1=5\%$) và hệ số tần số hệ thống:

$$\Delta P_{F,i}=-K_{F,i}\,P_{Fdm,i}\,\frac{\Delta f}{f_0},\qquad K'_{FHT}=\sum_i\frac{K_{F,i}P_{Fdm,i}}{f_0},\qquad K'_{HT}=K'_{FHT}+K'_{pt},\qquad \Delta f=-\frac{\Delta P}{K'_{HT}}$$

Với $K_{F,i}P_{Fdm,i}=K1\cdot MBASE_i$ và $K'_{pt}=0$ (tải trong mô hình không phụ thuộc tần số):

$$K'_{HT}=\frac{20\times 10\,173{,}9}{60}=\mathbf{3391{,}3\ \text{MW/Hz}}$$

Điều kiện áp dụng: trạng thái xác lập, governor chưa chạm giới hạn ($G_{10}$ chạm PMAX khi $\Delta P\gtrsim 111\ \text{MW}$, nên bước 60 MW nằm trong vùng tuyến tính), điểm đặt không đổi.

## 3. Cách đo trong mô phỏng

- Tần số hệ thống: $f_{COI}=f_0\left(1+\dfrac{\sum_i MBASE_i\,\Delta\omega_i}{\sum_i MBASE_i}\right)$ (các máy cùng $H$ nên trọng số $H\cdot MBASE$ tỉ lệ MBASE).
- Trạng thái trước nhiễu: trung bình $t\in[5,10)\ \text{s}$. Trạng thái xác lập: trung bình $t\in[100,120]\ \text{s}$.
- $\Delta f_{xl}=f_{ss}-f_{pre}$; $K_f^{\text{đo}}=\dfrac{\Delta P}{-\Delta f_{xl}}$.
- **Kf đo chính thức dùng $\Delta P=\sum\Delta P_e$** (công suất điện thực sự đưa vào lưới). $\sum\Delta P_m$ dùng để đối chiếu.
- Không dùng tần số cực tiểu để tính đặc tính tĩnh.

## 4. Kết quả

| Đại lượng | Giá trị |
|---|---:|
| $f_{pre}$ | 59,999964 Hz |
| $f_{ss}$ | 59,983212 Hz |
| $\Delta f_{xl}$ | $-0{,}016752$ Hz |
| Cực tiểu (mẫu 0,1 s) | 59,968902 Hz tại $t=13{,}3$ s |
| Độ trôi cuối (100–120 s) | $-7{,}4\times10^{-7}$ Hz/s |

### 4.1. So sánh Kf

| Cách tính | $\Delta P$ (MW) | $K_f^{\text{đo}}$ (MW/Hz) | So với 3391,3 |
|---|---:|---:|---:|
| **Theo $\sum P_e$ (chính)** | 56,531 | **3374,5** | $-0{,}49\%$ |
| Theo $\sum P_m$ | 57,358 | 3423,9 | $+0{,}96\%$ |
| Theo tải thực đo được | 54,752 | 3268,4 | $-3{,}62\%$ |
| Theo $\Delta P$ yêu cầu (60 MW) | 60,000 | 3581,6 | $+5{,}6\%$ |

### 4.2. So sánh $\Delta f$ xác lập

| $\Delta P$ dùng để dự đoán | $\Delta f$ dự đoán (Hz) | Đo (Hz) | Lệch |
|---|---:|---:|---:|
| 60 MW (yêu cầu) | $-0{,}017692$ | $-0{,}016752$ | $-5{,}3\%$ |
| 56,53 MW ($\sum\Delta P_e$) | $-0{,}016669$ | $-0{,}016752$ | $+0{,}5\%$ |

## 5. Cân bằng công suất (đo được; hai thành phần giữa là suy luận từ hiệu số)

| Thành phần | MW |
|---|---:|
| $\Delta P$ yêu cầu (đặt thêm tại bus 20) | +60,00 |
| Giảm tải do điện áp tụt (tải phụ thuộc điện áp) | −5,25 |
| = $\Delta P$ tải thực | 54,75 |
| Tăng tổn thất mạng | +1,78 |
| = $\Delta P_e$ các máy phát | 56,53 |
| Tăng tổn thất đồng stator ($R_aI^2$) | +0,83 |
| = $\Delta P_m$ turbine | 57,36 |

Tải tại bus 20 tăng $59{,}41\ \text{MW}$ (không đủ 60); các tải còn lại giảm do điện áp.

## 6. Phân chia theo từng máy (xác lập)

Dự đoán $=K1\cdot MBASE_i\cdot|\Delta f_{COI}|/f_0$.

| Máy | Bus | $MBASE$ | $\Delta P_e$ đo (MW) | $\Delta P_m$ đo (MW) | $\Delta P$ dự đoán (MW) |
|---|---:|---:|---:|---:|---:|
| G10 | 30 | 275,0 | 1,52 | 1,52 | 1,54 |
| G2 | 31 | 836,0 | 4,48 | 4,72 | 4,67 |
| G3 | 32 | 843,7 | 4,72 | 4,76 | 4,71 |
| G4 | 33 | 1174,8 | 6,61 | 6,63 | 6,56 |
| G5 | 34 | 1080,2 | 6,09 | 6,10 | 6,03 |
| G6 | 35 | 1085,7 | 5,70 | 6,13 | 6,06 |
| G7 | 36 | 1025,2 | 5,77 | 5,78 | 5,72 |
| G8 | 37 | 970,2 | 5,43 | 5,47 | 5,42 |
| G9 | 38 | 1684,1 | 9,46 | 9,48 | 9,40 |
| G1 | 39 | 1199,0 | 6,76 | 6,77 | 6,70 |
| **Tổng** | | 10 173,9 | **56,53** | **57,36** | **56,81** |

Các máy nhận công suất tỉ lệ MBASE đúng như droop; không máy nào chạm PMAX.

## 7. Giải thích sai lệch

1. **Sai lệch lớn nhất (≈5%) giữa dự đoán dùng 60 MW và đo** là do tải thực không tăng đúng 60 MW. Tải ZIP của case phụ thuộc điện áp: điện áp tụt làm các tải còn lại giảm 5,25 MW. Lý thuyết bỏ qua hiệu ứng này. Khi dùng $\sum\Delta P_e$ thay cho 60 MW, sai lệch còn $+0{,}5\%$.
2. **Tổn thất mạng tăng 1,78 MW**: máy phát phải cấp thêm phần này ngoài phần tải tăng.
3. **$P_m\neq P_e$ (G31, G35 rõ nhất)** là tổn thất đồng stator $Z_R I^2\,MBASE$ với $Z_R$ trong `ZSORCE` của RAW; khớp 10/10 máy đến 0,01 MW (G31: 20,16 MW; G35: 28,46 MW trước nhiễu). Vì vậy $\sum P_e$ là đại lượng đúng để tính Kf của hệ.
4. **Đáp ứng chưa xác lập tuyệt đối**: tần số còn nhích rất chậm; một bước nhỏ khoảng $t\approx 86{,}5\div89\ \text{s}$ ($+0{,}057$ mHz, $\approx -0{,}07$ MW) chưa rõ nguyên nhân. Ảnh hưởng $\approx 0{,}3\%$ của $\Delta f_{xl}$; cửa sổ đo nằm sau sự kiện này.
5. **Tần số trước nhiễu** lệch $-3{,}6\times10^{-5}$ Hz là dư âm khởi tạo ($\approx0{,}2\%$ của $\Delta f_{xl}$); dùng $f_{pre}$ làm mốc là đúng.

## 8. Hạn chế đã biết

- **$\Delta P_m$ lớn hơn dự đoán từ droop khoảng 0,96%** ($57{,}358$ so với $56{,}812\ \text{MW}$; từng máy $+0{,}8\div1{,}2\%$, riêng G30 $-0{,}012\ \text{MW}$). Đã loại trừ: trôi nền (`flat_final` trôi $<0{,}005\ \text{MW}$ sau 60 s), thay đổi GREF (bằng 0), chưa xác lập, tổn thất stator. **Chưa rõ nguyên nhân.** Giả thuyết chưa kiểm chứng: PSS®E thực thi IEESGO khác nhẹ so với sơ đồ trong manual (ví dụ cách xử lý $T_6=0$). Có thể chẩn đoán bằng bản sao DYR đặt $K_2=0$.
- Kf lý thuyết dùng $K'_{pt}=0$ vì mô hình tải không có thành phần theo tần số. Chưa kiểm chứng riêng bằng mô phỏng.
- Kiểm tra hội tụ theo bước giải: xem `step_size_comparison.json`; chưa khẳng định hội tụ tuyệt đối.
- Case là biến thể của IEEE39 chuẩn (tải bus 3, 4, 7, 12, 16, 20, 29, 31, 39 khác; bus 7, 8, 31 điện áp thấp). Kf lý thuyết không phụ thuộc các khác biệt này, nhưng điện áp và tải thực thì có.

## 9. Kết luận ngắn

$K'_{HT}=3391{,}3\ \text{MW/Hz}$ mô tả tốt đáp ứng sơ cấp: Kf đo theo $\sum P_e$ là $3374{,}5\ \text{MW/Hz}$ ($-0{,}49\%$), theo $\sum P_m$ là $3423{,}9\ \text{MW/Hz}$ ($+0{,}96\%$). Sai lệch 5% khi so với $\Delta P=60\ \text{MW}$ chủ yếu do tải phụ thuộc điện áp.
