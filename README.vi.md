# AGY Office HTML Studio 1.0.0-rc.3

Plugin độc lập với Office Viewer cũ. HTML là giao diện chỉnh sửa; DOCX là file lưu chính. Mở Word, cuộn liên tục, xem ảnh tự động, sửa vùng văn bản đủ điều kiện, Save changes lưu DOCX gốc qua native API nếu host cấp quyền (10 MiB). File picker/workspace lớn: bật AGY_OFFICE_WORKSPACE và lưu bản DOCX mới, không ghi đè bản gốc.

Export HTML package xuất ZIP có index.html, mapping.json, assets. Agent chỉnh text trong data-edit-id, không thay đổi cấu trúc/thuộc tính; Review edited HTML kiểm tra rồi nạp bản nháp để người dùng lưu. CLI:

    python3 html_studio.py export source.docx new-html-folder
    python3 html_studio.py apply source.docx new-html-folder/index.html edited.docx

Giữ file nguồn không đổi, kiểm tra SHA-256; chỉ lưu thay đổi đã ánh xạ vào XML Word, giữ nguyên các phần còn lại. Không chuyển HTML tùy ý thành Office đầy đủ. Sửa file nguồn index.html bằng Agent/editor; thay đổi contenteditable trong trình duyệt thông thường không tự ghi vào file HTML. Excel/PPTX xem và round-trip HTML trong phạm vi giới hạn, Slide Studio tạo PPTX native; ONLYOFFICE chưa nhúng.

Hạn mức file 250 MiB, tổng 512 MiB, ảnh 16 MiB/32 MP; giới hạn native host vẫn 10 MiB. Cài bằng bash scripts/install-mac.sh. Tắt handler plugin cũ nếu xung đột. Chưa nghiệm thu Antigravity thật; xem RELEASE-GATE.md.

XLSX/PPTX: nút HTML roundtrip và CLI hỗ trợ xuất HTML rồi lưu bản Office mới cùng đuôi gốc. Excel sửa giá trị số/chuỗi inline đơn giản, không sửa công thức hoặc shared strings; cần tính lại công thức trong Office. PowerPoint sửa text run tường minh, giữ master/shape khác; chưa sửa layout trực tiếp qua HTML.

RC2: ưu tiên bấm file Office Agent vừa tạo để mở viewer trực tiếp, không xuất HTML trung gian. Antigravity App >=2.34.0; tắt handler Office cũ/trùng đuôi file, đóng và mở lại tab. Xử lý tool-input đến sớm, tránh mở trùng URI, Ctrl/Cmd+S cho Word, kiểm tra thay đổi file khi quay lại tab (tối đa một lần/15 giây), giữ draft khi xung đột. Không phải watcher liên tục. open_office(relative) chỉ đọc workspace được cấu hình sau xác nhận. Chưa kiểm thử host thật.

RC3: mở trực tiếp .drawio/.dio cùng viewer, hỗ trợ XML thường/nén, nhiều trang, zoom/fit, tìm và chọn node/edge gửi AI sau xác nhận. Hiển thị SVG offline gần đúng, hỗ trợ shape cơ bản, swimlane, nhóm/layer và connector. Không sửa file draw.io, không tải ảnh/link ngoài, stencil BPMN/AWS phức tạp chưa chính xác. Native 10 MiB; picker/backend draw.io 32 MiB. Xem DRAWIO.md.
