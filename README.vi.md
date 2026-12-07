# AGY Office Viewer 1.0.0-rc.5

Plugin đọc tài liệu Office cục bộ cho Antigravity App 2.34 trở lên, độc lập BYOM. Cài trên Mac (LibreOffice/Poppler tùy chọn cho chế độ bố cục trang):

```bash
brew install python poppler
brew install --cask libreoffice
bash scripts/install-mac.sh
```

Mở Office Viewer trong Plugins hoặc gọi `/office-viewer`. Bấm Open files hoặc mở file Office trong cây workspace. DOCX/PPTX mở nhanh nội dung text/bảng trực tiếp từ OOXML; khi cần bố cục trang chọn Page layout và dùng LibreOffice/Poppler; Excel có tab sheet, xem giá trị/formula đã lưu, di chuyển ô, lọc vùng đang hiển thị, chọn nhiều ô bằng Ctrl/Cmd. PDF có tìm kiếm, zoom, điều hướng trang. Không ghi vào file gốc. Chỉ chọn Ask selection nếu muốn gửi nội dung cho AI. File tab do Antigravity cấp tối đa 10 MiB, chọn local tối đa 50 MiB nếu host cho phép. PDF mặc định của host không bị thay thế.

**Giới hạn:** Đây là bản preview chức năng v0.3.0, chưa nghiệm thu trên Antigravity thật hoặc Mac của người dùng. Không có chỉnh sửa, so sánh phiên bản, OCR, tự động refresh hay toàn bộ định dạng Excel. LibreOffice cần font phù hợp và có thể render khác MS Office. Các bộ render không được sandbox bởi plugin; chỉ mở file đáng tin, cập nhật bộ render và dùng giới hạn mạng của hệ điều hành khi cần. Đọc README.md và TESTING.md để biết đầy đủ phạm vi.

Bản 0.2.0: chỉ cần Python cho xem nhanh DOCX/PPTX/XLSX/CSV/TXT; PDF riêng vẫn cần Poppler. Xem nhanh không giữ đầy đủ ảnh, biểu đồ, định dạng hay bố cục slide. Cache phạm vi/trang gần nhất và upload theo từng phần. Chưa benchmark hay nghiệm thu trên Antigravity thật.

Bản 0.3.0: XLSX lập chỉ mục SQLite cục bộ cho sheet đang xem, giới hạn 250.000 ô/24 MiB nội dung, vượt giới hạn quay về parser cũ. PPTX dựng canvas theo tọa độ shape trực tiếp, chưa hỗ trợ master, nhóm, ảnh, biểu đồ, xoay và style nâng cao; giữ chế độ PDF khi cần fidelity. Chưa đo tốc độ trên Mac.

RC2: xem trực tiếp chữ đậm/nghiêng/màu/cỡ chữ DOCX, ảnh PNG/JPEG nội bộ theo yêu cầu trong Word/PPT, tìm kiếm nội dung. XLSX giữ màu nền, màu chữ, căn lề và thông tin định dạng số (không tính lại công thức hoặc định dạng số đầy đủ). Giới hạn ảnh 384 KiB/12 megapixel, tổng file mở 200 MiB. Poppler/LibreOffice tùy chọn theo định dạng. Chưa nghiệm thu Antigravity thật; không phải bản stable.

RC3: Agent edit plan gửi vùng chọn để lập kế hoạch chỉnh sửa, chưa ghi file. Replace text thử nghiệm thay một text run duy nhất trong DOCX/PPTX đã mở từ host có quyền ghi. Kiểm tra SHA-256 trước/sau lưu; không có CAS nguyên tử nên cần sao lưu và tránh chỉnh đồng thời. Chưa nghiệm thu Antigravity thật.

## Slide Studio (tùy chọn)
Tạo PPTX editable từ JSON, 13 layout, 5 theme, chart/table native và speaker notes. Cài riêng Node.js/PptxGenJS, không ảnh hưởng viewer. Xem `slides/README.md` và skill `slide-studio`. Chưa tích hợp visual editor hay template import.

RC4: cuộn liên tục DOCX, tự tải nhóm 24 block; tìm và nhảy đến nội dung. Mở file local từ Antigravity, bật Edit document, sửa ngay đoạn văn cùng định dạng hoặc ô bảng đơn giản, lưu nhiều thay đổi (tối đa 100). Giữ bản nháp trong tab, kiểm tra SHA trước/sau ghi; không phải trình Word đầy đủ, chưa nghiệm thu host thật. Không tự lưu khi đóng tab; sao lưu file và tránh ghi đồng thời.

### Tận dụng ONLYOFFICE có sẵn (nghiên cứu)
Chạy `python3 scripts/onlyoffice-doctor.py` để kiểm tra thành phần cài trên Mac. Xem `ONLYOFFICE-INTEGRATION.md`. Chưa nhúng editor, không cài hoặc khởi động dịch vụ tự động.

RC5: ảnh DOCX tự tải khi cuộn, ảnh trong ô bảng, đúng thứ tự text/ảnh trong đoạn có drawing, zoom và gửi ảnh cho AI khi đồng ý (host cần hỗ trợ). PNG/JPEG tối đa 16 MiB, 32 megapixel; file picker/backend 250 MiB/file, tổng 512 MiB/phiên. Native host vẫn 10 MiB đọc/ghi. Đặt biến môi trường MCP `AGY_OFFICE_WORKSPACE` thành thư mục dự án tuyệt đối để mở snapshot chỉ đọc theo đường dẫn tương đối; mặc định tắt, không theo symlink. Không ghi trực tiếp file lớn. Chưa nghiệm thu trên Antigravity thật.

Ảnh tải tuần tự qua hàng đợi riêng, không giữ khóa thao tác UI trong suốt quá trình tải; upload dùng chunk 384 KiB. Có fixture PNG thực vượt 384 KiB và snapshot 12 MiB. Chưa benchmark file 250 MiB trên Mac.
