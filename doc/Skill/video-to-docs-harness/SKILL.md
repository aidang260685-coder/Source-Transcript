---
name: video-to-docs-harness
description: Xử lý video đào tạo/hướng dẫn phần mềm dài thành kho tri thức, tài liệu BA/Dev và hướng dẫn sử dụng có ảnh, theo harness engineering và graphify.
---

# Video đào tạo → Tri thức nghiệp vụ + BA/Dev Spec + User Guide

Dùng cho video dài (nhiều giờ, nhiều buổi) như đào tạo BSC/KPI hay hướng dẫn một ứng dụng. Skill này thay thế video-to-ba-ui-docs bằng hai lớp: HARNESS (làm việc nhiều phiên mà không mất trạng thái, có kiểm chứng) và GRAPHIFY (hợp nhất tri thức xuyên suốt các đoạn video thành đồ thị).

## 0. Nguyên tắc bất biến
1. Repo là nguồn sự thật: trạng thái nằm trong file (progress.md, feature_list.json, evidence/, kb/), không nằm trong trí nhớ hội thoại.
2. Mỗi phiên chỉ làm MỘT segment. Không làm dở nhiều việc.
3. Chỉ đánh dấu verified khi verify pass. Không sửa feature_list.json để che việc chưa xong.
4. Evidence-first: mọi khẳng định gắn [IMG-xx @mm:ss] hoặc [TRANSCRIPT mm:ss]. Nhãn: [OBS] thấy/nghe trực tiếp, [INF] suy luận có nêu lý do, [TBD] chưa rõ cần BA xác nhận, [HINT] gợi ý kỹ thuật chưa được video xác nhận. Không bịa rule, công thức, schema, API.
5. Che dữ liệu nhạy cảm (tên người, SĐT, email, số liệu thật của công ty, token) trước khi đưa ảnh vào tài liệu.
6. Cuối mỗi phiên để lại trạng thái sạch: progress.md đã cập nhật, file hợp lệ, không bỏ dở giữa chừng.

## 1. Cấu trúc thư mục dự án
```
project/
  AGENTS.md            quy tắc + lệnh kiểm chứng (mục 2)
  init.sh              kiểm tra công cụ, in trạng thái
  feature_list.json    danh sách segment + trạng thái
  progress.md          nhật ký từng phiên
  evidence/            audio.mp3, transcript.md (có mm:ss), frames/, evidence_log.csv
  kb/                  SEG-xx.md: tri thức có cấu trúc (đầu vào graphify)
  graphify-out/        graph.json, GRAPH_REPORT.md, graph.html
  docs/                BA_Dev_Spec.md, User_Guide.md, Training_Guide.md, images/
  verify/verify.py     kiểm chứng tự động (mục 8)
```

## 2. Phiên khởi tạo (chỉ làm một lần)
1. Hỏi tối đa 4 câu còn thiếu: phần mềm/module và phiên bản; đối tượng đọc (người dùng cuối, BA/Dev, hay cả hai); có gộp lý thuyết nghiệp vụ không; dữ liệu nào cần che.
2. Tạo cấu trúc mục 1. init.sh kiểm tra: ffmpeg, ffprobe, tesseract (OCR vie+eng), python, graphify.
3. Viết AGENTS.md gồm: các nguyên tắc mục 0; quy trình mỗi phiên (mục 3); lệnh kiểm chứng: `python verify/verify.py`.
4. Tạo feature_list.json với trường: video, segments[]. Mỗi segment có: id (SEG-01...), range (mm:ss-mm:ss), topic, type (knowledge | app-ops | mixed), status (todo | in_progress | verified), evidence_done, kb_done, graph_done, outputs[], notes.
5. Tạo progress.md với các mục: Đã xong, Đang làm, Bị chặn/TBD, Việc kế tiếp, Ghi chú công cụ.

## 3. Nghi thức mỗi phiên làm việc
Đầu phiên: đọc progress.md và feature_list.json, chạy init.sh, chọn segment ưu tiên cao nhất chưa verified. Chỉ làm segment đó. Cuối phiên: chạy verify, cập nhật progress.md và trạng thái segment.

## 4. Nạp video và chia segment
```
ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4
ffmpeg -i video.mp4 -vn -ac 1 -ar 16000 -b:a 32k evidence/audio.mp3
ffmpeg -i video.mp4 -vf "select='gt(scene,0.08)',showinfo,scale=1280:-2" -vsync vfr evidence/frames/raw_%04d.jpg 2> evidence/showinfo.log
```
- Fallback nếu ít đổi cảnh: `-vf fps=1/10`. Lấy mốc giờ từ pts_time trong showinfo.log; khử ảnh trùng; tạo contact sheet để duyệt nhanh bằng Read.
- Transcript: dùng faster-whisper nếu chạy được (graphify[video] có sẵn); nếu không, xin người dùng cung cấp. Lưu transcript.md theo từng dòng có mốc mm:ss.
- Chia segment theo chương nội dung (đổi chủ đề trong transcript, đổi màn hình lớn), khoảng 10-25 phút mỗi segment. Ghi vào feature_list.json.
- Đặt tên ảnh: IMG-XX_mmss_ten-man-hinh.jpg. Giữ nhiều nhất khoảng 60 ảnh mỗi tài liệu; hơn thì tách theo module.

## 5. Vòng lặp mỗi segment
1. Evidence Log: thêm dòng vào evidence_log.csv (IMG, mm:ss, màn hình, hành động, quan sát nhãn/giá trị/thông báo, lời nói liên quan, mức OBS/INF/TBD).
2. Xem ảnh bằng Read; OCR để đọc nhãn chính xác. Chụp cả trạng thái trước và sau khi bấm nút gây popup, toast hoặc đổi dữ liệu.
3. Viết kb/SEG-xx.md theo mẫu dưới, chỉ dựa trên Evidence Log:
```
# SEG-03 | 12:30-25:10 | chủ đề
## Entities
- [Perspective] Tài chính
- [KPI] Tên KPI | công thức/đơn vị/tỷ trọng nếu có [OBS @14:22]
## Relations
- KPI:Tên KPI --thuộc--> Perspective:Tài chính [OBS @14:22]
- Objective:X --được đo bởi--> KPI:Y [INF: lý do]
## Screens
- SCR-02 Tên màn hình [IMG-07 @16:03] trường: ...; trạng thái: ...
## Rules
- BR-03 Điều kiện → Kết quả [IMG-07 @16:03] [OBS]
## TBD
- Câu hỏi chưa rõ
```
4. Cập nhật feature_list.json (evidence_done, kb_done) và progress.md.

## 6. Graphify: hợp nhất tri thức
Graphify biến thư mục kb/ (cùng transcript, ảnh) thành đồ thị tri thức: graph.json, GRAPH_REPORT.md, graph.html.
- Cài trên máy người dùng (khuyến nghị chạy trong Claude Code): `uv tool install "graphifyy[video]"`, `graphify install`, rồi `/graphify ./kb`; khi kb đổi dùng `/graphify ./kb --update`.
- Dùng đồ thị cho 5 việc:
  a. Từ điển chuẩn: gộp tên gọi khác nhau của cùng khái niệm (KPI/chỉ tiêu/chỉ số) về một tên.
  b. Nhất quán xuyên segment: cùng một KPI có hai công thức hoặc hai tỷ trọng khác nhau thì hạ về [TBD], không chọn bừa.
  c. Dàn ý tài liệu: các nút trung tâm và cụm (community) trong GRAPH_REPORT.md gợi ý chương/mục.
  d. Truy vết: `graphify query` hỏi quan hệ (KPI nào thuộc góc nhìn nào, màn hình nào nhập trường nào) thay vì đọc lại toàn bộ.
  e. Độ phủ: mỗi nút loại KPI/Screen/Rule trong đồ thị phải xuất hiện trong tài liệu.
- Quan hệ do graphify suy ra (mức tin cậy thấp/mơ hồ) không phải bằng chứng: chỉ dùng khi đối chiếu lại được với Evidence Log, nếu không ghi [TBD].
- Nếu không cài được graphify: tạo graph.json đơn giản bằng Python/networkx từ các dòng Entities và Relations trong kb/, ghi chú trong progress.md rằng đang dùng phương án thay thế.

## 7. Tổng hợp tài liệu (sau khi mọi segment có kb_done và graph_done)
A. BA & Dev Spec: Context & Actor; mô hình tri thức nghiệp vụ (với BSC: 4 góc nhìn, mục tiêu, KPI, công thức đo, ĐVT, tỷ trọng, chỉ tiêu năm/quý, người chịu trách nhiệm, ngưỡng RAG, cách chấm điểm); Happy Path [IMG-XX]; Screen Inventory & Navigation; UI & Component Mapping; Field Dictionary; Business Rules BR-XX; Data & API Hints [HINT] (với SQL Server: có thể phác payload XML và tham số stored procedure, luôn gắn [HINT]); Acceptance Criteria Given/When/Then (có ca âm); Edge Cases & TBD gom cuối; bảng Traceability BR - IMG - AC.
B. Hướng dẫn sử dụng (`User_Guide.md`): mục đích, điều kiện trước, từng tác vụ gồm bước đánh số, mỗi bước một ảnh, câu lệnh ngắn bắt đầu bằng động từ, kết quả mong đợi, lưu ý/cảnh báo, lỗi thường gặp (chỉ lấy lỗi có trong video). Không dùng thuật ngữ kỹ thuật hay BR-XX.
C. Tài liệu Training nội bộ (`Training_Guide.md` — thay thế việc ngồi xem video): mục tiêu bài học, tóm tắt luồng nghiệp vụ tổng thể (đối chiếu chéo từ transcript + UI), lộ trình thực hành từng phần có ảnh minh họa (đã cắt bỏ màn hình phụ/webcam nếu có), checklist tự kiểm tra cho học viên và các lỗi hay gặp.
Định dạng: Markdown kèm docs/images/ mặc định. Nếu cần .docx/PDF dùng font an toàn tiếng Việt (Arial/Times New Roman) và nhúng ảnh đúng thứ tự bước.

## 8. Kiểm chứng (feedback loop bắt buộc)
Tạo verify/verify.py với các kiểm tra tối thiểu:
```python
import re, sys, json, pathlib
R = pathlib.Path('.')
errs = []
for f in ['docs/BA_Dev_Spec.md', 'docs/User_Guide.md']:
    p = R / f
    if not p.exists():
        continue
    t = p.read_text(encoding='utf-8')
    for img in re.findall(r'[!][[][^]]*[]][(]([^)]+)[)]', t):
        if not (R / 'docs' / img).exists():
            errs.append(f + ': thieu anh ' + img)
    for line in t.splitlines():
        if re.match(r'^[-| ]*BR-[0-9]+', line) and not re.search(r'IMG-[0-9]+|TRANSCRIPT', line):
            errs.append(f + ': BR thieu nguon: ' + line[:60])
fl = json.load(open('feature_list.json', encoding='utf-8'))
for s in fl['segments']:
    if s['status'] == 'verified' and not (s.get('kb_done') and s.get('graph_done')):
        errs.append(s['id'] + ': verified nhung chua du kb/graph')
for e in errs:
    print(e)
if not errs:
    print('OK')
sys.exit(1 if errs else 0)
```
Kiểm tra thủ công bổ sung: số bước bằng số ảnh; mốc mm:ss khớp trạng thái UI trong ảnh; mọi [TBD] nằm ở cuối; đã che dữ liệu nhạy cảm; soát chính tả tiếng Việt (skill vietnamese-spellcheck nếu có).
Kiểm chứng độc lập: nếu có Agent/subagent, giao cho một agent chưa từng thấy quá trình làm việc, chỉ có Evidence Log, ảnh và tài liệu, rà ít nhất 5 bước ngẫu nhiên mỗi segment và báo sai lệch. Chỉ khi pass mới chuyển segment sang verified.

## 9. Bàn giao
Gửi file bằng SendUserFile, nêu một hai câu kết quả, danh sách [TBD] cần BA xác nhận, và việc kế tiếp. Không kể lại từng bước.

## Lưu ý
- Không xác nhận hành vi backend chỉ vì UI trông như vậy.
- Video không tiếng hoặc thiếu transcript: phân tích từ khung hình, dùng nhiều [INF]/[TBD] hơn và nói rõ giới hạn.
- Nếu phiên bị ngắt giữa chừng, phiên sau tiếp tục từ progress.md, không làm lại từ đầu.
