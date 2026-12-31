# Hướng dẫn

Dán link YouTube, nhận số liệu, rồi để Claude viết ra công thức.

## Cài một lần

```sh
./setup.sh
```

Cần Python 3.10 trở lên và ffmpeg, nên có thêm Node.js.

## Cách dùng nhanh nhất

Mở thư mục này trong Claude Code rồi nhắn:

> Phân tích video này: https://www.youtube.com/watch?v=...

> Phân tích kênh @tenkenh

> Quét ngách "3d animation tutorial"

Claude chạy tool, đọc số liệu và hình, rồi viết `formula.md`.

## Chỉ lấy số liệu

```sh
./formula video "link"
./formula channel @tenkenh
./formula niche "từ khóa"
```

Kết quả nằm trong `out/`: `report.md` là báo cáo, `facts.json` là số liệu thô, `formula.md` là công thức do Claude viết.

## Đọc báo cáo

- **× trung vị**: video gấp mấy lần mức thường của kênh. Từ 3× đáng xem, từ 10× rất mạnh.
- **Thắng / thua**: điều cả hai nhóm đều có thì không phải bí quyết.
- **Xem lại nhiều nhất**: đoạn khán giả tua lại, không phải tỷ lệ giữ chân.

Đổi ngôn ngữ mặc định trong `config.json` (`"vi"` hoặc `"en"`).

Không đăng công khai thư mục `out/`: trong đó có hình, lời thoại và bình luận của người khác.
