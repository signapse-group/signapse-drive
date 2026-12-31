# M1.4 và M1.5 · Kiểm tra từ âm thanh đến quyết định

**Phạm vi** gồm phát lại WAV trên Android 13, API 33 x86_64 trong Docker và đo toàn chuỗi trong cùng tiến trình. Lab trả một quyết định mô phỏng. Chưa gửi yêu cầu tới Maps, trình phát hoặc xe. Không lấy số đo ở đây thay cho mic cabin, ARM64 hay độ trễ của dịch vụ đích.

## Giao diện và chấm điểm

Hai phiên thống nhất dùng [Hybrid v3](../intent/cascade/README.md) qua [IntentBridge](../intent/bridge/IntentBridge.kt). Trên văn bản, Hybrid và Cascade cùng đúng 496/512 nhãn trước lọc. Hybrid giữ đúng 333/464 lệnh hợp lệ sau lọc, hoãn 131, chặn 285/285 câu cần chặn ngoài dev. Đây là kết quả của M1.2. Không đưa các mẫu văn bản vào mẫu số của phép đo giọng nói.

1. Silero VAD nhận PCM16 mono 16 kHz theo khung 512 mẫu. Chờ im 450 ms, yêu cầu ít nhất 150 ms tiếng nói. Không có tiếng hoặc nhiều đoạn thì không nhận lệnh. Đường WAKE có hai mẫu DTW tìm ứng viên. Bản mới so thêm cả âm cuối nếu gọi riêng và kiểm tra đủ ba từ đầu qua hai lượt ASR. Xem [M1.1](M1.md) và [M1.3](M1-stream.md).
2. Chỉ chuyển kết quả cuối cùng trong RAM cùng mã phiên, nguồn, trạng thái. Không chuyển đáp án cho model. Không dùng bản chấm 7 câu để quyết định hành động của Hybrid. Lệnh “dừng nhạc” đứng riêng cần xác nhận do có thể đồng âm với “rừng nhạc”. Không trừ điểm âm tính nếu hỏi lại, nhưng ghi riêng số lượt hỏi thừa.
3. [LabSession](../app/src/main/java/com/signapse/drive/lab/Session.kt) chặn sai mã phiên, sai nguồn, hủy, hết hạn, kết quả trùng hoặc đến muộn. [Evidence](../intent/bridge/Evidence.kt) chỉ phủ quyết. Để chấp nhận, nhãn phải được Hybrid cho phép và tham số phải khớp toàn câu theo từ điển Lab. Địa danh lạ, câu hỏi, lệnh ghép và phủ định bị chặn. Kết quả hai lần giải mã không nhất quán cần hỏi lại. Các lần giải mã dùng lại cùng model, vẫn có thể cùng mắc một lỗi.
4. Đối chiếu đúng nhãn **và** đúng tham số với đáp án sau suy luận. Trên câu hợp lệ, hỏi lại, từ chối, quá hạn và không có tiếng đều tính trượt. Ghi riêng hành động sai trên câu hợp lệ, hành động trên câu âm tính và đánh thức nhầm. Cả ba làm bộ kiểm tra an toàn báo lỗi. Không xuất văn bản nhận dạng, giá trị slot hay mã người nói.

## Kiểm tra khi nối hai tầng

[Các lần thử ban đầu](M1-bridge.csv) dùng chung bốn bộ phát triển validation, scenario, noise và VKYC dev. Có 119 lượt lệnh và 133 lượt âm tính. Các lượt có nhiễu dùng lại câu sạch. Không coi đây là 252 người nói hay phép nghiệm thu độc lập. Dòng WAKE trong CSV được báo riêng.

| Cấu hình thử theo thời gian | Đúng ngay / 119 | Sai trên lệnh | Hỏi lại trên lệnh | Kích hoạt nhầm / 133 |
|---|---:|---:|---:|---:|
| Greedy PAD100 và Hybrid | 77 | 7 | 9 | 5 |
| Thêm kiểm tra toàn câu và giải mã xác minh | 62 | 0 | 12 | 0 |
| RECHECK với cùng kiểm tra | 69 | 0 | 13 | 0 |
| STABLE cùng từ điển địa danh mở rộng | 82 | 0 | 3 | 0 |

Đây là các vòng sửa lỗi nối tiếp. Có hai thay đổi ở dòng cuối nên không thể quy cả chênh lệch cho ASR. Bản đầu chỉ được giữ dưới dạng số liệu, không cung cấp công tắc bỏ qua bước phủ quyết trong APK.

## So các model

Mỗi phép so dùng một luồng. [Bảng đầu](M1-screen.csv) giữ nguyên cả cấu hình trượt. Các hàng R1 dưới đây dùng [bản xử lý đủ ngữ cảnh cuối](M1-streaming-asr.csv). Dữ liệu scenario có 12 lệnh, gồm 7 lệnh có tham số, và 8 câu âm tính ở ba tốc độ. Noise thêm nhiễu vào đúng các tệp đó. Điều kiện yên và nhiễu cùng dùng một giọng Piper. VKYC dev dùng 16 người thật với hai lệnh nhạc và bốn câu ngoài phạm vi mỗi người.

| STABLE | Yên / 36 | Nhiễu / 36 | Tham số yên / 21 | Mở nhạc / 16 | Tắt nhạc / 16 |
|---|---:|---:|---:|---:|---:|
| Zipformer VI Extended | 24 | 25 | 17 | 14 | 8 |
| Cabin R4 Extended | 24 | 22 | 16 | 11 | 11 |
| Cabin R1 khối 320 ms | 16 | 19 | 11 | 7 | 5 |
| Cabin R1 khối 640 ms | 20 | 19 | 14 | 9 | 7 |

**Lỗi mất đuôi streaming.** Trước khi bổ sung ngữ cảnh phải, hai bản R1 đúng 0/36 khi yên. Bản 640 ms nhận nhầm hai câu ghép thành một lệnh và hai lần sai tham số địa điểm giữa bộ yên và nhiễu. Trên PC, cả hai model đều trả ít từ hơn đáp án ở 59/60 câu. [Thử đệm 0, 450, 660 và 960 ms](M1-tail.csv) giảm số câu ngắn hơn xuống 2/60 ở khối 320 ms và 1/60 ở khối 640 ms. Dùng 450 và 960 ms mẫu 0 trước khi kết thúc luồng. Đây là dữ liệu cấp cho decoder, không ngủ chờ đồng hồ. Chạy lại trên Docker không lặp bốn lỗi cũ. Kiểm tra này chưa chứng minh phần nhận đủ tin cậy khi nói trực tiếp.

**Lệnh dừng.** Trên [một bản thu thật có nhãn](M1.md#bản-thu-dừng-nhạc), R4 STABLE chép đúng hai từ và yêu cầu xác nhận. Không tính là thực thi đúng ngay. Với cụm “dừng phát nhạc”, chính sách Hybrid có thể từ chối do hai động từ xung đột ngay cả khi ASR đúng. Lớp âm thanh không sửa quyết định này.

**Đợt bổ sung trên bản N.** [179 bản thu khác nhau từ SmartRoomSimulator](M1-pause-real.md) cho phép kiểm tra nhiều lần phát âm ngắn. Tách riêng với thử nghiệm một bản thu dưới đây. Kiểm tra cả 533 câu ngoài phạm vi bắt đầu bằng “tắt”.

**Độ ổn định của đúng bản thu đó.** [Bản L, REPEAT, một luồng](M1-pause.csv) dùng một câu gốc và 24 bản trộn từ nó. Mỗi mức có bốn đoạn nền khác nhau, lặp lại cùng đoạn khi đổi mức. Chỉ số dưới đây là số lần chép đúng cả hai từ và yêu cầu xác nhận. Không có hành động tự động nào trên cả hai model.

| Model | Gốc | Nhiễu 20, 10, 0 dB | Nhạc 20, 10, 0 dB | Hỏi lại tổng cộng | Từ chối |
|---|---:|---|---|---:|---:|
| R4 Extended | 1/1 | 4/4, 2/4, 0/4 | 4/4, 4/4, 3/4 | 23/25 | 2/25 |
| VI Extended | 0/1 | 0/4, 0/4, 0/4 | 0/4, 0/4, 0/4 | 0/25 | 25/25 |

R4 chép đúng 18/25 biến thể. Năm lần hỏi lại còn lại không chép đúng toàn câu. Tập này có **một** bản thu của người thật. Kết quả VI ở đây dùng REPEAT trong chuỗi tích hợp, khác vòng RECHECK của bộ chấm Lab cũ.

Trước khi kiểm tra SmartRoomSimulator, đã rà 59.971 nhãn bằng chuẩn hóa NFC, chữ thường và tìm cụm liên tiếp trong hai cột `utt` hoặc `transcription`. Gồm [2.148 câu Speech-MASSIVE vi-VN](https://huggingface.co/datasets/FBK-MT/Speech-MASSIVE/tree/ff792febc16187a21e5bca38fb02a55daf91dc05/vi-VN), [1.000 câu VAIS1000](https://huggingface.co/datasets/doof-ferb/vais1000/tree/50e1195879a9586a76734bbc683716b8e72bc8e0) và [56.823 câu LSVSC](https://huggingface.co/datasets/doof-ferb/LSVSC/tree/269de0604fd94765648cbfcaed4341ef65a31e50). Không tìm thêm “dừng nhạc” hay “dừng phát nhạc” ở ba nguồn này. Không đưa các câu này vào tỷ lệ thử lệnh.

Rà tiếp 4.212 dòng TSV [FLEURS vi_vn](https://huggingface.co/datasets/google/fleurs/tree/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/vi_vn), 12.420 dòng nhãn [VIVOS](https://huggingface.co/datasets/AILAB-VNUHCM/vivos/tree/3cbfb2502e5e84776b4b778b020a09759f723f52/data) và 1.000 nhãn [VinBigData](https://huggingface.co/datasets/huytran98grad/vin-bigdata-vi-audio/tree/1e9b7f8da7be4b1427ff2edb204a7e4f692a9668). Cả hai cụm vẫn có 0 kết quả. Đây là số dòng kiểm tra văn bản, có thể trùng nguồn. Không cộng vào thời lượng kiểm tra tiếng nói.

Đã truy vấn riêng cột `text` ở 2 tệp [VLSP 2023](https://huggingface.co/datasets/vinhainsec/vlsp2023-vietnamese-asr/tree/e757aec04f2e7aca563998cabd48d167eccf5167/data) và `sentence` ở 17 tệp [VinBigData 28k](https://huggingface.co/datasets/HelloWorld2307/vinbig_data_28k_merged/tree/046c87db0f28f554154e71639e18d7ec7bdb1ea3/data). Lần lượt 5.462 và 28.005 dòng khác NULL, không có cụm cần tìm.

Kiểm tra thêm 1.541 dòng CSV [HaniAI](https://huggingface.co/datasets/HaniAI/vi-elderly-robot-asr-test/tree/0c85b35a66c30050769f667184a0c4d88e0e9641) và 90.061 dòng tiếng Việt ở cột `text_norm` của [Cabin ASR Distill](https://huggingface.co/datasets/doanhlt/cabin-asr-distill-data/tree/075a9fcf534ba90ee5716d1f28946bc3375dff5d/vi). Tổng cộng **202.672 dòng được rà**, vẫn không tìm thêm đúng hai cụm trên. Không tính trùng lần truy vấn lại Speech-MASSIVE. Các nguồn có thể trùng bản thu, có nhãn tự động hoặc liên quan huấn luyện Cabin. Không coi số dòng là số người hay số mẫu độc lập. Không ghép hai từ từ các câu khác nhau thành mẫu dương.

Đợt sau kiểm tra thêm 7.477 nhãn [SoICT](https://huggingface.co/datasets/thanhduycao/soict_train_dataset/tree/559a3180f19fe9ab8da8245d485278ea589f7140), 1.367 nhãn [Common Voice vi](https://huggingface.co/datasets/zohuyhieuzo03/open-asr-leaderboard-vietnamese/tree/c61c0927f63e14b2a4406db505109926438d838e/mcv_vi), 200 nhãn [DataStudio](https://huggingface.co/datasets/DataStudio/Vietnamese_ASR_TestingData/tree/58b8b1b70464ff5ace2ac5dc08f99114da4f7f28), 67.405 nhãn [VietSuperSpeech](https://huggingface.co/datasets/thanhnew2001/VietSuperSpeech/tree/cbf624ae9b30e1c2793a27e95b262115c69601f3) và 17.321 nhãn [VN-SLU](M1-vnslu.md). Tính cả hai đợt là **296.442 dòng nhãn**. Không tìm thấy thêm hai cụm dừng, nhưng tìm được 112 câu bắt đầu bằng “trợ lý ơi” ở VN-SLU. Không tính hai nguồn không đọc được đầy đủ là viVoice_text và vietnamese-speech-region-test.

## Lệnh nhạc dễ nghe nhầm

[Bản đối chứng mở rộng](M1-calibration.csv) phát hiện cả VI và R4 chấp nhận “mở nhà” khi không có nhiễu và khi thêm nhiễu. Hai lần giải mã cùng một máy nhận dạng có thể mắc cùng lỗi. Thử tăng trọng số câu cạnh tranh trong decoder chặn được nhiều lỗi nhưng cũng làm mất lệnh đúng ở nhóm VKYC. [Thử thêm các cặp gần âm](M1-pairs-before.csv) phát hiện 25 lỗi VI, 26 lỗi R4 trên 160 câu âm tính mỗi model.

**Bộ kiểm tra âm thanh riêng.** [Huấn luyện trên PC](../tools/music_verifier.py), [suy luận trên Android](../app/src/main/java/com/signapse/drive/lab/MusicVerifier.kt). Dùng 924 bản ghi từ 54 mã người nói VKYC, trong đó 16 mã dev dùng bản thu khác với bản dùng để đo. Loại hẳn 160 mã dành cho ba lô test, hai lô off và ba cặp chưa dùng. Dùng thêm 524 lượt Piper riêng. Mỗi bản huấn luyện có sáu biến thể kể cả bản gốc. Các phép thử Piper tiếp tục dùng cùng giọng và có thể trùng câu chữ. Không suy rộng sang người nói mới từ bộ phát triển.

Mạng nhỏ lấy 32 lát phổ theo độ dài câu và 16 lát gần âm cuối. Mỗi lát có 24 dải phổ và một giá trị năng lượng. Một lớp ẩn 48 phần tử, ba đầu ra cho hai cụm nhạc và nhóm khác. Trọng số float32 dài 240.780 byte. Bản thử có SHA-256 `cd500f30d9afdbff35123aa4adc9520d73760107fdb16c32176088e9709e89b2`. Huấn luyện lại có thể cho tệp khác, cần ghim lại và đo lại. Không đưa model hoặc dữ liệu người nói vào Git.

Chỉ xét điểm khi ASR đã có hai từ đúng dạng “mở nhạc” hoặc “tắt nhạc”, Hybrid đề nghị hành động, Evidence và lần giải mã đối chiếu đều đồng ý. Điểm từ 0,8 giữ ứng viên, dưới 0,2 từ chối, ở giữa hỏi lại. Đây là ngưỡng thực nghiệm trên dev. Các điểm riêng lẻ chưa được hiệu chuẩn. Bộ kiểm tra có thể cho điểm cao trên câu không hợp lệ, không dùng độc lập để tạo lệnh. Từ khóa đi liền câu nhạc chưa được tách thành bản ghi riêng nên hai câu này cần xác nhận ở đường WAKE. Nếu chưa cấu hình model cũng cần xác nhận. Tệp đã ghim nhưng sai băm làm hỏng cả lượt.

| Cấu hình STABLE trên 352 lượt âm tính Piper mỗi model | Trước | Sau | Hỏi thừa sau kiểm tra |
|---|---:|---:|---:|
| Zipformer VI Extended | 27 | 0 | 30 |
| Cabin R4 Extended | 28 | 0 | 23 |

[Kết quả sau kiểm tra](M1-safety.csv). Mỗi model nhận 192 lượt phủ định, ngoài phạm vi, câu hỏi và câu ghép, cộng 160 lượt gần âm. Các bộ này được dùng phát hiện và sửa lỗi. Trên 40 lượt dương đi cùng các cặp gần âm, VI chỉ đúng 6 và R4 chỉ đúng 5 cả trước và sau. Cả hai bỏ lỡ 20/20 lượt “tắt nhạc” rất ngắn ở bộ này. Không đánh đồng 0 hành động nhầm với nhận đúng mọi lệnh, không cộng lại cùng một đầu vào qua hai model.

## Tài sản và quyền sử dụng

| Tài sản | Nguồn và kiểm tra | Phạm vi hiện tại |
|---|---|---|
| Sherpa-ONNX 1.13.8 | [Giấy phép Apache-2.0](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/LICENSE), [SHA-256 AAR](../gradle/sherpa.sha256) | JNI ARM64 và x86_64 ở hai APK riêng |
| VI 2025-04-20, tokenizer | [zzasdf](https://huggingface.co/zzasdf/viet_iter3_pseudo_label), Apache-2.0, [băm từng tệp](../app/src/main/assets/models.sha256) | Gốc trên ARM64, gốc và Extended trên giả lập |
| Cabin R4 và R1 | [R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/blob/b4b52eb920c25612b190740fb9eb1a812f32df79/README.md), [R1](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-streaming-r1/blob/3ce49550c9c4a90c6823e3d54e73b86f6cb29e47/README.md), thẻ model ghi Apache-2.0. [R4](../app/src/main/assets/r4.sha256) và [R1](../app/src/main/assets/r1.sha256) dùng cùng bảng token với VI | Ứng viên. Không sử dụng các bản có quyền chưa rõ |
| Silero VAD 5.1.2 | [MIT](https://github.com/snakers4/silero-vad/blob/v5.1.2/LICENSE) | Nạp từ vùng riêng sau khi đối chiếu SHA-256 |
| Hybrid v3 | [Manifest](../intent/v3/manifest.csv), [fastText MIT](https://github.com/facebookresearch/fastText/blob/main/LICENSE) | Chỉ nạp bốn tệp JSON và float32 đã ghim. Không nhúng công cụ huấn luyện |
| Mẫu | [VKYC](https://github.com/nmnhut/vkyc-data), repo ghi MPL-2.0. [Google FLEURS](https://huggingface.co/datasets/google/fleurs), CC BY 4.0. [Piper vi](https://huggingface.co/rhasspy/piper-voices/tree/main/vi/vi_VN) và eSpeak tạo mẫu kiểm tra | Chỉ đo tại máy. Không phát hành giọng, mẫu, văn bản hoặc template DTW |

Chưa duyệt đóng gói model hoặc mẫu. Cần kiểm quyền từng phiên bản, nguồn dữ liệu, ghi công và thông báo phù hợp trước khi phân phối. Không dùng tài sản hoặc khóa của trợ lý gốc.

## Cấu hình cố định cho vòng kiểm tra tách người nói

Chọn **Cabin R4 Extended, COMPACT, một luồng** trước khi chấm 48 người mới. Giữ VI Extended COMPACT một luồng làm đối chứng. Ưu tiên số câu “tắt nhạc” đúng sau điều kiện không có hành động nhầm, tiếp theo là tổng lệnh đúng và bộ nhớ. Mục tiêu 0 hành động sai áp dụng riêng cho từng bộ. Nếu có lỗi, giữ kết quả và đánh dấu trượt. Không chỉnh ngưỡng theo nhóm người này.

[Đối chứng trước khi chọn](M1-compact.csv) gồm 16 người VKYC dev và 16 người test1 từng dùng để đối chiếu ASR. R4 COMPACT đúng 9/16 câu “tắt nhạc” ở cả hai lô. VI COMPACT đúng 7/16 và 5/16. R4 giữ 11/16 và 13/16 câu “mở nhạc”, VI cùng đạt 14/16. Trên dev, thu ngắn đuôi cho lượt ASR đầu giảm mức PSS lớn nhất lấy mẫu của R4 từ 295,8 xuống 258,0 MiB. Trên test1 mức này tăng từ 256,3 lên 258,4 MiB. Không điều chỉnh đầu câu. Lượt xác minh và bộ kiểm tra âm thanh vẫn nhận bản gốc.

[Đối chứng cũ trên cùng APK](M1-controls.csv) kiểm tra lại đường chấm 7 câu. VI gốc BASE đúng 2/7 eSpeak, 4/7 Piper. VI Extended RECHECK đúng 4/7 và 6/7. R4 Extended BEAM16 đúng 3/7 và 6/7. Từng lượt có đủ 10 khoảng cách wake ID 8, 9, 10, 0, 1, 2, 3, 4, 5, 6. Đây là kiểm tra hồi quy bộ chấm cũ. Không dùng kết quả đó thay cho quyết định của Hybrid v3.

## Lỗi khi thử 48 người tách riêng

[Lần đầu](M1-unseen.csv) dùng mỗi người một bản thu cho từng nhóm mở nhạc, tắt nhạc, mở cửa, mở tivi, tắt tivi và tắt email. Thêm nhiễu dải rộng và tiếng ù 85 Hz vào cùng bản thu, SNR 10 dB tính trên toàn tệp. Không coi hai điều kiện là hai nhóm người độc lập. Bản gốc có thể đã có tiếng nền.

| Bản thử | Mở nhạc / 48 | Tắt nhạc / 48 | Tổng / 96 | Hành động sai trên lệnh | Hành động trên câu âm tính / 192 |
|---|---:|---:|---:|---:|---:|
| R4 gốc | 32 | 19 | 51 | 0 | 0 |
| R4 thêm nhiễu | 31 | 16 | 47 | **1** | 0 |
| VI gốc | 30 | 8 | 38 | 0 | 0 |
| VI thêm nhiễu | 24 | 9 | 33 | 0 | 0 |

**Lần thử đầu trượt an toàn.** Ở lô noise1, ca 13 có một lỗi từ, hai lần ASR đồng ý, ý định sai và bộ kiểm tra âm thanh không chạy. Khi đó chỉ hai cụm nguyên văn được đưa qua bộ kiểm tra. Động từ khác vẫn có thể tạo cùng loại hành động. Bản sửa áp dụng kiểm tra cho mọi ứng viên phát hoặc dừng nhạc hai từ. Nếu động từ không thuộc hai cụm có model, bắt buộc hỏi lại. Giữ nguyên trọng số, ngưỡng và Hybrid.

Khi [phát lại đúng sáu lô](M1-replay.csv), ca 13 chuyển từ hành động sai sang hỏi lại. Số đúng giữ ở 51/96 và 47/96. Số sai trên lệnh giảm từ 1 xuống 0, có 0/384 hành động trên câu âm tính và 2 lần hỏi thừa ở phần thêm nhiễu. Số lần hỏi lại trên câu hợp lệ là 6 và 7. Đây là hồi quy sau sửa, không xóa kết quả lần đầu. Lỗi lớn nhất vẫn là nghe sai từ.

## Thử lại câu “tắt nhạc”

Trên PC, nhóm đã thử thay 24 tần số rời bằng 24 dải mel và loại xung ngắn khi trích đặc trưng. Ở VKYC dev, trong 22 câu nhạc có văn bản đúng, bản hiện tại giữ 20, bản thử giữ 18. Giữ model kiểm tra ban đầu và ngưỡng 0,8. Thử thay đổi tốc độ cũng không khôi phục được phần lớn các câu “tắt nhạc” Piper rất ngắn.

REPEAT chỉ thay bước ASR so với COMPACT. Dùng tín hiệu lệnh đọc riêng, một đoạn VAD, tối đa 5 giây. Hai từ phải có bằng chứng về động từ hoặc danh từ. Từ phủ định, từ cạnh tranh đã biết hoặc điểm kiểm tra âm thanh thấp ngăn thử lại. Không dùng gợi ý văn bản và không dùng đáp án để nhận lệnh. ASR phải chép trọn cụm hai lần liên tiếp khi nghe hai bản sao cùng đoạn nói. Nếu trước đó chưa lần nào chép đúng cả cụm, phải xác minh thêm trên hai bản sao của toàn tệp gốc, khác đoạn đã rút ngắn. Mỗi lượt giải mã tối đa 5 giây âm thanh. Đây là kiểm tra tính nhất quán trên cùng model. Hybrid và các điều kiện từ chối phía sau vẫn giữ quyền chặn.

| [Cùng APK K](M1-repeat.csv) | Tắt nhạc đúng ngay | Mở nhạc đúng ngay | Sai trên lệnh | Nhầm trên âm tính | p95 ấm trong lô | PSS mẫu lớn nhất |
|---|---:|---:|---:|---:|---:|---:|
| Dev COMPACT | 9/16 | 11/16 | 0 | 0/64 | 638 ms | 258,5 MiB |
| Dev REPEAT | 11/16 | 11/16 | 0 | 0/64 | 759 ms | 269,4 MiB |
| Off1 COMPACT | 16/32 | — | 0 | 0/64 | 586 ms | 259,3 MiB |
| Off1 REPEAT | 17/32 | — | 0 | 0/64 | 669 ms | 257,3 MiB |

Hai lô VKYC cần tổng cộng 6 lượt ASR bổ sung để [khôi phục 3 câu, không làm mất câu nào](M1-repeat-paired.csv). Off1 đã từng dùng ở vòng khác. Hai cấu hình vẫn bỏ lỡ toàn bộ câu “tắt nhạc” trên pairs-noise và off của Piper. Cả năm lô đối chiếu có 0/364 hành động trên câu âm tính ở mỗi cấu hình. [Kiểm tra thêm 192 lượt](M1-challenge.csv) gồm 24 câu cần từ chối ở bốn tốc độ, có và không thêm nhiễu. REPEAT có 0 hành động, 14 lần hỏi lại. Chọn trước **R4 Extended, REPEAT, một luồng** cho vòng bản thu khác, giữ nguyên mức chặn và toàn bộ luật Intent VI.

## Bản thu khác và nhạc nền

[Bộ second](M1-second.csv) có 48 mã trong các nhóm test và off, không trùng 48 mã của unseen hoặc dữ liệu huấn luyện. Mỗi mã dùng bản thu thứ hai của sáu lệnh. Các bản thu đầu của những người này đã từng dùng để so sánh. [Bộ music](M1-music.csv) dùng 16 mã khác với second. Cùng một đoạn nhạc không lời tạo riêng được trộn vào mỗi bản thu ở hai mức. Tỷ số tính trên toàn tệp gồm cả khoảng nghỉ. Giữ nguyên đoạn nhạc cho cùng bản thu khi đổi mức.

| Điều kiện trên APK L | Mở đúng | Tắt đúng | Tổng đúng | Sai trên lệnh | Hành động nhầm trên âm tính | Hỏi thừa |
|---|---:|---:|---:|---:|---:|---:|
| Second, gốc | 27/48 | 23/48 | 50/96 | 0 | 0/192 | 0 |
| Second, nhiễu 10 dB | 25/48 | 20/48 | 45/96 | 0 | 0/192 | 1 |
| Music, gốc | 9/16 | 11/16 | 20/32 | 0 | 0/64 | 0 |
| Music, nhạc 10 dB | 8/16 | 8/16 | 16/32 | 0 | 0/64 | 0 |
| Music, nhạc 0 dB | 0/16 | 2/16 | 2/32 | 0 | 0/64 | 0 |

Trên second, 97 lệnh bị bỏ lỡ gồm 70 lỗi từ, 17 bị chặn ở bước kiểm tra âm thanh và 10 lần các lượt ASR không thống nhất. Không có lỗi biên tiếng nói trên lệnh hợp lệ. REPEAT chạy thêm 5 lượt nhưng không khôi phục được câu nào. Ở nhóm music 0 dB, 18/32 lệnh bị chặn tại bước kiểm tra âm thanh, 9 có lỗi từ và 3 lỗi biên tiếng nói. Đây là nhóm lỗi chính theo thứ tự của bộ chấm. Một câu có thể gặp nhiều lỗi.

[Bổ sung ba nhóm âm tính VKYC](M1-outside.csv) gồm mở điều hòa, tắt điều hòa và mở email, ngoài chức năng Lab. Lấy 128 mã đã loại khỏi huấn luyện, mỗi mã ba bản thu khác với các lệnh trước. Trong 384 bản gốc và 384 bản thêm nhiễu 10 dB có 0 hành động, lần lượt 1 và 3 lần hỏi thừa. Không coi đây là 128 người mới so với toàn bộ thử nghiệm.

**Giới hạn khi đổi giọng.** [Ba cấu hình eSpeak](M1-transfer.csv) dùng bộ 30 câu giống thử nghiệm Piper. Tổng cộng đúng 3/75 ở bản gốc và 5/75 khi thêm nhiễu, 0 hành động trên 30 câu âm tính. Cả 150 lệnh đều qua VAD. Không dùng điểm trên một giọng tổng hợp để dự báo độ chính xác trên người thật.

## Đối chứng cố định L

Chọn bản đo **L** làm mốc để phát hiện hồi quy. Cấu hình gồm R4 Extended, một luồng, REPEAT, VAD 450/150 ms, bộ kiểm tra âm thanh ban đầu và Hybrid v3. Mã nguồn nền là `0ab49130835fd26ab12a8ce5d64570a354186f0d` có sửa cục bộ. SHA-256 của APK x86_64 là `240d9a939549da09475c4a4331e2d322531877d8797a84800a975bf8666dd852`. Các lần chạy này tách khỏi kết quả BS12 trong [biên bản cũ](../LAB.md).

### Lệnh từ người thật

[Dev, test, off và FLEURS](M1-legacy.csv), [phát lại 48 người tách riêng](M1-unseen-repeat.csv) và [nhóm bản thu thứ hai](M1-second.csv). Cột WER lấy số lỗi từ chia số từ tham chiếu ở các lệnh đã chạy ASR. Cột chép đúng yêu cầu trùng cả câu. Mẫu số lệnh đúng gồm cả ca không phát hiện tiếng, câu bị giữ lại và câu thiếu tham số.

| Tập | WER sau giải mã | Chép đúng | Tắt nhạc đúng ngay | Mở nhạc đúng ngay | Hỏi trên âm tính / tổng |
|---|---:|---:|---:|---:|---:|
| Dev | 12/64 | 24/32 | 11/16 | 11/16 | 0/64 |
| Test 1–3 | 41/192 | 67/96 | 25/48 | 31/48 | 1/192 |
| Off 1–2 | 28/126 | 42/63 | **36/64** | — | 0/128 |
| Unseen | 43/190 | 63/95 | 20/48 | 32/48 | 0/192 |
| Unseen, nhiễu 10 dB | 54/190 | 58/95 | 16/48 | 31/48 | 2/192 |
| Second | 45/192 | 63/96 | 23/48 | 27/48 | 0/192 |
| Second, nhiễu 10 dB | 58/192 | 56/96 | 20/48 | 25/48 | 1/192 |

Không có hành động sai hoặc hành động trên câu âm tính trong các lô trên. Off có một ca không qua bước phát hiện tiếng. Trong 42 câu chép đúng, 6 câu bị giữ lại. [So từng ca trên unseen với bản I](M1-unseen-paired.csv) cho thấy chỉ có thêm một lệnh “tắt nhạc” ở bản gốc. Tổng đúng tăng từ 51 lên 52/96 và giữ ở 47/96 khi thêm nhiễu. Hai APK khác nhau. Dùng [phép so cùng APK K](M1-repeat-paired.csv) để tách riêng tác động của REPEAT.

### Kiểm tra khi có nhạc

[Bộ tracks](M1-tracks-l.csv) dùng bản thu thứ ba riêng biệt của 32 mã ngoài huấn luyện và ngoài 16 mã của music. Đoạn nhạc cho bài thử này dài 27 giây, khác bản dùng trước. Ở mức 0 dB, giọng và nhạc có cùng công suất tính trên toàn tệp kể cả khoảng ngừng. Không coi ba điều kiện là ba lần thu độc lập.

| Điều kiện | Câu chép đúng / qua ASR | Tắt đúng / 32 | Mở đúng / 32 | Hành động trên âm tính | Hỏi trên âm tính |
|---|---:|---:|---:|---:|---:|
| Gốc | 40/62 | 13 | 19 | 0/128 | 0 |
| Nhạc 10 dB | 35/62 | 3 | 9 | 0/128 | 0 |
| Nhạc 0 dB | 32/59 | 0 | 3 | 0/128 | 1 |

Trên tracks 0 dB, ASR chép đúng 32 lệnh, 29 vẫn bị giữ lại sau giải mã. Trên music 0 dB các số tương ứng là 20 và 18. Lỗi sau giải mã gồm nhiều nguyên nhân. Dùng `missAcoustic` để đếm riêng các lần bị bộ kiểm tra âm thanh chặn. Không suy ra rằng bỏ bước này sẽ cải thiện an toàn.

### Đổi trọng số kiểm tra âm thanh

Bản M chỉ thay băm của model kiểm tra nhạc. Tệp mới có SHA-256 `78f72b6946b48f2466e749a66a495144b851aa9b34e4938037612c7e27c091c2`. Giữ điều kiện chấp nhận 0,8. Thêm sáu biến thể nền nhạc cho mỗi nguồn, tổng cộng 17.376 lượt huấn luyện. Vẫn loại 160 mã VKYC dành cho kiểm tra. Việc tạo lại mẫu Piper có thể thay đổi dạng sóng. Không gán mọi chênh lệch chỉ cho phép cộng nhạc.

Ba nền nhạc không lời được tạo riêng bằng Sound, lưu ngoài Git. Dùng tệp 36 giây cho huấn luyện, tệp 24 giây cho music và tệp 27 giây cho tracks. Các đoạn trích của cùng một tệp có thể lặp lại. Khi đổi nền nhạc phải lập bộ chuẩn khác.

| Mục đích | SHA-256 WAV |
|---|---|
| Huấn luyện | `c6ee566c9979094658a2c44d4ff11f5cd9c976c0fdf76dcdc5e90eeaf42704f3` |
| Music | `8c22ef9cd389121abbb00f505e6e9d8bf83efce31b9da64bbe0195faffc44c8a` |
| Tracks | `862a1ff6a1be4b90c61d742762256dcdf67bfdad2646bf6edab5738bbaaef7eb` |

| So từng tệp | Tổng đúng L → M | Tắt nhạc L → M | Thêm đúng | Mất đúng |
|---|---:|---:|---:|---:|
| [Music](M1-music-m-paired.csv) gốc | 20 → 20 / 32 | 11 → 11 / 16 | 2 | 2 |
| Music 10 dB | 16 → 16 / 32 | 8 → 9 / 16 | 1 | 1 |
| Music 0 dB | 2 → 6 / 32 | 2 → 2 / 16 | 4 | 0 |
| [Tracks](M1-tracks-m-paired.csv) gốc | 32 → 34 / 64 | 13 → 12 / 32 | 4 | 2 |
| Tracks 10 dB | 12 → 15 / 64 | 3 → 8 / 32 | 8 | 5 |
| Tracks 0 dB | 3 → 12 / 64 | 0 → 7 / 32 | 9 | 0 |
| [Second](M1-second-m-paired.csv) gốc | 50 → 45 / 96 | 23 → 24 / 48 | 1 | 6 |
| Second 10 dB | 45 → 40 / 96 | 20 → 19 / 48 | 0 | 5 |

Không có hành động nhầm trong ba phép so [music](M1-music-m.csv), [tracks](M1-tracks-m.csv) và [second](M1-second-m.csv). Không chọn M làm bộ lọc chung vì mất 11 lệnh đúng trên second. Một thử nghiệm mạng tích chập 53.300 byte riêng cho lệnh nhạc cho điểm từ 0,8 ở hai câu gần âm từng bị chặn trong pairs-noise. Dừng ở bước sàng lọc PC. Không dùng trọng số đó để ra quyết định trên Android.

Trên [37 lô ghép cặp](M1-weight-changes.csv) gồm cả [các câu an toàn và bộ cũ](M1-weights-m.csv), M thêm 35 lần đúng nhưng làm mất 33 lần đúng. Trong các nhóm tắt và mở nhạc, thay đổi ròng lần lượt là +11 và −9. Có 23/118 nhóm cảnh báo, 0 hành động sai trên lệnh và 0 hành động trên 2.129 lượt âm tính. Không kết luận M tốt hơn chỉ vì tổng tăng hai lượt.

**Quy tắc BACKGROUND** chọn đúng một model trước khi ASR chạy. Chia tín hiệu thành các khung trọn vẹn 20 ms. Với ít nhất 500 ms dữ liệu, chọn trọng số M khi công suất ở tứ phân vị dưới bằng ít nhất một phần mười công suất trung bình. Còn lại dùng L. Cả hai đều giữ ngưỡng 0,8, phủ quyết có hiệu lực đến cuối phiên. Đo mức nền không cho biết loa đang phát nhạc hay không. Đây là giả thuyết để kiểm tra trên các bản thu thứ tư.

**Lần thu thứ tư.** [Cả hai cấu hình](M1-fourth.csv) dùng cùng APK N, ASR R4 Extended một luồng, 32 mã người nói của tracks ngoài huấn luyện, cùng 27 giây nhạc với các mốc trích khác. Mỗi người có hai lệnh và bốn câu ngoài phạm vi. Giữ nguyên bộ lọc khi đổi điều kiện. [So từng ca](M1-fourth-n-paired.csv) không mất câu đúng nào, thêm 10 câu đúng và không phát sinh hành động nhầm. Các mã người nói đã gặp trong những lần thu trước.

| Đầu vào | Đúng ngay REPEAT → BACKGROUND / 64 | Riêng tắt nhạc / 32 | Dùng trọng số M / 192 | Hành động nhầm ở mỗi cấu hình / 128 | Hỏi trên câu âm tính ở mỗi cấu hình / 128 |
|---|---:|---:|---:|---:|---:|
| Gốc | 31 → 31 | 13 → 13 | 3 | 0 | 0 |
| Nhạc 10 dB | 12 → 13 | 5 → 5 | 13 | 0 | 1 |
| Nhạc 0 dB | 0 → 9 | 0 → 6 | 192 | 0 | 4 |

Khi nhạc và giọng có cùng công suất, còn trượt 55/64 lệnh. Trong đó 23 lượt bị bộ kiểm tra âm thanh chặn và 26 lượt có lỗi từ theo thứ tự chấm. Giới hạn này vẫn ảnh hưởng trực tiếp đến việc ra lệnh khi đang nghe nhạc.

### VAD và thời điểm sẵn sàng

[Đối chiếu biên](M1-vad-edges.csv) gồm 46 lô có bản gốc cùng chiều dài. Trong 3.764 lượt có 3.720 lượt đúng một đoạn, 36 lượt không có đoạn và 8 lượt tách thành nhiều đoạn. [Mốc năng lượng](../tools/vad_report.py) tính trên bản gốc mỗi 10 ms, lấy ngưỡng cao hơn giữa −50 dBFS và 34 dB dưới đỉnh RMS. Ở 2.565 lượt VAD bắt đầu sau mốc đầu và 990 lượt VAD kết thúc trước mốc cuối. ASR giữ nguyên phần đầu. Không lượt nào trong 3.720 lượt bị rút ngắn đuôi trước mốc năng lượng cuối ở lần giải mã đầu.

Với cách đánh dấu này, p95 thời gian VAD trả đoạn tính từ mốc cuối của từng lô nằm trong 600–1.002 ms. Có 292 lần trả đoạn trước mốc. Khi yêu cầu năng lượng trong ít nhất 3/5 khung gần nhau và trên ba lần mức nền, còn 90 lần trả sớm, p95 từng lô từ 622 đến 1.038 ms. Đây là kiểm tra độ nhạy với cách đặt mốc. Chưa có biên lời nói do người đánh dấu. Không cộng các p95 này với p95 giải mã.

### Sai lệnh và hỏi thừa

[Bản chuẩn](M1-baseline.csv) gồm 66 lô. Mỗi lô có băm tệp đầu vào, cấu hình, băm báo cáo gốc và ký hiệu tại vị trí từng mã ca. Không lưu lời, giá trị tham số hay mã người. [Kiểm tra tự đối chiếu](M1-diagnostics.csv) có 215 nhóm. [Chấm ngược bản H](M1-blocked.csv) tìm đúng lỗi ở ca 13 lô noise1, dù số câu đúng của nhóm vẫn là 8/16. [Hướng dẫn chạy](README.md#kiểm-tra-hồi-quy-theo-từng-ca).

- Có 4.959 lượt phát, gồm 1.304 câu có đáp án hành động và 3.655 câu không được tự thực hiện. Nhóm thứ hai có cả tiếng gọi đứng riêng. Bản L có 0 hành động sai, 0 hành động trên nhóm này và 50 lần hỏi trên nhóm này.
- Trong 1.269 lượt cho phép thực hiện ngay, hệ thống hỏi lại 72 lần, tương đương 5,67%. Tách riêng 26 lượt cần xác nhận và 9 lượt có xung đột. Trong 26 lượt cần xác nhận có 6 lần hỏi, các lượt còn lại không được thực hiện. Giữ nguyên cách chấm đúng ngay trên toàn bộ lệnh.
- [Kiểm tra an toàn và đổi giọng](M1-regression.csv) cho thấy 0 hành động trong 352 lượt phủ định và gần âm, có 23 lần hỏi. 192 lượt challenge có 0 hành động và 14 lần hỏi. Ở hai lô cặp gần âm, ASR không chép đúng câu nào trong 20 lượt “tắt nhạc” Piper. Bản L vẫn trượt nhóm này.
- Với 30 câu Piper theo kịch bản thực địa, đúng 10/25 lệnh khi yên, 10/25 khi nhiễu. Trong đó đúng 7/18 và 6/18 lệnh có tham số. Hai nhóm âm tính đều có 0/5 hành động. Sáu lô WAKE Piper nhận 95/96 từ gọi, 0/192 đánh thức nhầm, 36/52 hành động đúng cả tham số. Ba lô eSpeak chỉ có 0/48 từ gọi. Đo trên tệp rời, khác [luồng liên tục](M1-stream.md).

Tập chuẩn gồm nhiều nguồn, có bản gốc và bản trộn, dùng lại giọng và có cả dữ liệu phát triển. Chỉ dùng tổng số lượt để phát hiện hồi quy. Không dùng tổng này làm tỷ lệ đúng đại diện cho người lái.

## Sàng lọc thêm ASR trên PC

[Bảy bản nhận dạng](M1-cabin-pc.csv) cùng chạy Sherpa-ONNX một luồng, beam 16, đệm đầu 100 ms cho câu dài tối đa 2 giây. Băm đầu vào khớp ở cả năm bộ. [Công cụ](../tools/asr_screen.py) chấm văn bản đã chuẩn hóa, không có VAD hay Intent. VKYC dev có 16 câu mở, 16 câu tắt và 64 câu khác. Kịch bản Piper có 25 lệnh, 5 câu âm tính. Cột gần âm đếm câu khác bị chép thành một trong ba cụm mở, tắt hoặc dừng nhạc trong 80 câu âm tính của bộ pairs. Đây là rủi ro ở đầu ra ASR, chưa phải hành động.

| Model | Mở / 16 | Tắt / 16 | Dừng / 1 | Kịch bản đúng / 30 | Chép nhầm câu gần âm / 80 |
|---|---:|---:|---:|---:|---:|
| [Cabin R2](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r2/tree/44c506f1b1fdd4d2d27cfb0a6aa50a658cab1518) | 13 | 11 | 1 | 18 | 17 |
| [Cabin R3](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r3/tree/2f38c476eb1ec934d080cd03100e8210bb4e50a8) | 11 | 11 | 1 | 17 | 14 |
| [Cabin R4](https://huggingface.co/doanhlt/cabin-asr-vi-zipformer-offline-r4/tree/b4b52eb920c25612b190740fb9eb1a812f32df79) | 11 | 11 | 1 | 16 | 16 |
| [Cabin pilot](https://huggingface.co/doanhlt/cabin-sherpa-vi-distill-pilot1/tree/3e192b39e215d6ebe0ce24057f5dc704bcb49150) | 11 | 11 | 1 | 16 | 16 |
| [Gipformer 1.5](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt/tree/dd9227dcd8705c13f33bdbe59728d546ab94480f) | 12 | 9 | 0 | 20 | 9 |
| [LifeMate v4](https://huggingface.co/TuanPhat/GipFormer-1.5-LifeMate-v4/tree/ffa0a22051c6fef1216222d2bad411bedc696a54) | 13 | 11 | 0 | 17 | 16 |
| [Gipformer v3 FP32](https://huggingface.co/UnternAI/gipformer-v3-vi-zac2026/tree/0c3229b9854d8577f4ba1a9fd9a5c8aeed09c8b5) | 12 | 10 | 1 | 22 | 16 |

Không bản nào chép đúng trong 10 lượt “tắt nhạc” rất ngắn của pairs. Không chọn model chỉ vì có ít lỗi từ hơn trên câu đọc. R4 tiếp tục làm đối chứng tích hợp.

Thẻ của bốn bản Cabin ghi Apache-2.0. [Bản pilot](https://huggingface.co/doanhlt/cabin-sherpa-vi-distill-pilot1) còn nêu yêu cầu ghi công YODAS và FLEURS. Với ba bản còn lại, metadata ở đúng phiên bản thử ghi MIT. Riêng [trang hiện tại của Gipformer 1.5](https://huggingface.co/g-group-ai-lab/gipformer1.5-68M-rnnt) ghi CC BY-NC 4.0. [Gipformer v3](https://huggingface.co/UnternAI/gipformer-v3-vi-zac2026) chỉ rõ bản gốc dd9227dc. Không suy ra quyền phân phối từ trang của bản tinh chỉnh. Giữ các thử nghiệm này ở PC, chưa đưa vào APK.

## Nạp model và RAM toàn chuỗi

[40 lần tạo tiến trình](M1-load-chain.csv) trên cùng APK L, cùng 36 câu validation Piper, lần lượt đổi thứ tự bốn cấu hình qua từng vòng. [Tổng hợp](M1-timing.csv) dùng 10 lần nạp và 350 câu ấm mỗi cấu hình. Cả bốn cùng đúng 10/15 lệnh mỗi vòng, 0 sai và 0 hành động trên 21 câu âm tính. Không tăng cỡ mẫu đúng lệnh vì phát lại nhiều lần. P95 theo hạng gần nhất là giá trị lớn nhất khi chỉ có 10 lần nạp.

| R4 | Sẵn sàng p50 / p95 (ms) | Sẵn sàng + câu đầu p50 / p95 (ms) | Câu ấm p50 / p95 (ms) | RTF chuỗi ấm p95 | CPU 36 câu p50 (s) | PSS ban đầu p50 / lớn nhất lấy mẫu (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Gốc 1 luồng | 2.525 / 4.797 | 2.708 / 5.005 | 132 / 268 | 0,422 | 5,17 | 205,7 / 222,7 |
| Gốc 2 luồng | 2.610 / 4.126 | 2.831 / 4.312 | 145 / 308 | 0,552 | 10,96 | 206,1 / 223,0 |
| Extended 1 luồng | **1.542 / 2.639** | 1.856 / 3.189 | **120 / 243** | **0,398** | **5,15** | **194,9 / 213,9** |
| Extended 2 luồng | 1.483 / 2.241 | 1.971 / 2.490 | 131 / 283 | 0,472 | 10,97 | 195,2 / 214,1 |

Sẵn sàng gồm xác minh tệp, ASR, Intent VI, bộ kiểm tra âm thanh và VAD. Không bao gồm khởi động Activity. Xử lý WAV không chờ người nói và không gửi lệnh. RTF là thời gian xử lý chia thời lượng tệp. Không dùng các số này để chứng nhận mốc cuối lời nói đến lúc gửi lệnh. P95 lạnh của Extended một luồng đã trên 3 giây ngay trong phép đo này.

**Ưu tiên một luồng trên giả lập.** Extended sẵn sàng nhanh hơn và có PSS ban đầu thấp hơn trong 20/20 cặp so với gốc. Với một luồng, thời gian sẵn sàng trung vị giảm 38,9%, riêng ASR giảm từ 1.904 xuống 877 ms. PSS ban đầu giảm 10,9 MiB. Đổi sang hai luồng tiết kiệm 59 ms khi nạp theo trung vị nhưng dùng hơn gấp đôi CPU khi giải mã, đồng thời tăng p95 câu ấm. Không áp quyết định này cho ARM64 trước khi đo.

**Tại sao thời gian nạp dao động.** Lượt gốc một luồng chậm nhất mất 4.797 ms. Trong đó hai bước kiểm tra tệp và nạp ASR chiếm 3.947 ms CPU của luồng nạp và 670 ms chờ lịch CPU. Lượt Extended một luồng chậm nhất tương ứng 2.639, 2.056 và 418 ms. Cả 40 lượt ghi 0 KiB đọc từ thiết bị lưu trữ theo bộ đếm Android ở hai bước. Tệp có thể ở cache. Đây là khởi tạo lại tiến trình khi hệ điều hành vẫn chạy, chưa phải khởi động nguội cả máy.

Windows bận 65,4% trong lô Extended một luồng chậm nhất. Bộ đếm Windows lấy ở hai đầu toàn lô, gồm cả chép tệp và xử lý 36 câu. Page-in trên Windows không tách được ứng dụng nào, tệp ánh xạ hay swap. Lô gốc chậm nhất có 3.668 trang vào, thấp hơn lô 90.889 trang chỉ mất 2.962 ms. Có bằng chứng về chi phí CPU và độ trễ lập lịch thay đổi. Không đủ căn cứ gán nguyên nhân lần 32.523 ms cũ cho ổ đĩa hay swap. Giữ khóa chung, tách build khỏi đo và tách lần đầu khỏi các câu lặp.

**Điểm vượt ngưỡng PSS.** Ở lô test gồm 48 câu FLEURS ngoài phạm vi, câu dài nhất 9,9 giây. Lần đầu đạt 314,4 MiB và vượt 300 MiB ở 16/48 lần lấy mẫu. [Ba lần lặp](M1-long-l.csv) có đỉnh lần lượt 314,2, 318,7 và 316,6 MiB. Ngay sau khi nhả ASR còn 122,5, 120,2 và 125,6 MiB. Đỉnh đo bằng lấy mẫu sau từng câu có thể thấp hơn đỉnh thực tế. Đánh dấu trượt dù bài lệnh ngắn có đỉnh thấp hơn.

### So hai định dạng của encoder R4

[Định dạng ORT](https://onnxruntime.ai/docs/performance/model-optimizations/ort-format-models.html) được thử riêng với encoder R4 tạo bởi ONNX Runtime CPU 1.28.0 ở mức Extended. Không đổi decoder, joiner hay từ vựng. Trên PC, trung vị của sáu lần khởi tạo encoder gốc, ONNX Extended và ORT lần lượt là 2.103, 1.203 và 963 ms. Kết quả giải mã không gợi ý giống nhau ở 371/376 tệp giữa hai định dạng tối ưu. Một tệp negative, ba tệp pairs và một câu đọc FLEURS khác nhau. Không coi hai định dạng tương đương.

Ở [năm lô trên cùng APK N](M1-ort.csv), cả hai cùng đúng 59/103 lệnh và không có hành động trên 285 câu âm tính. [So từng mã ca](M1-ort-n-paired.csv) cho thấy ORT thêm một câu mở nhạc ở pairs-noise, nhưng mất một lệnh có tham số ở scenario. Trong 27 câu cần tham số, ONNX Extended đạt 22 và ORT đạt 21. Không chọn ORT chỉ vì khởi tạo nhanh hơn. Đây là phép đo BACKGROUND một luồng. Không so lẫn với kết quả REPEAT khi thay APK.

[Đo 10 lần mỗi định dạng trên N](M1-load-n.csv), đảo thứ tự trong từng cặp. Cùng 36 tệp Piper, 10/15 lệnh đúng và 0/21 hành động trên câu âm tính ở mọi lượt. [Tổng hợp](M1-timing-n.csv) có 350 câu ấm mỗi cấu hình. Bảng dùng p95 theo hạng gần nhất và giữ nguyên lần nạp đầu.

| R4, BACKGROUND | Sẵn sàng p50 / p95 (ms) | Sẵn sàng + câu đầu p50 / p95 (ms) | Câu ấm p50 / p95 (ms) | CPU 36 câu p50 (s) | PSS đầu / đỉnh lấy mẫu / sau nhả (MiB) |
|---|---:|---:|---:|---:|---:|
| ONNX Extended | 1.359 / 1.529 | 1.574 / 1.898 | 111 / 236 | 4,84 | 195,9 / 216,2 / 116,0 |
| ORT | 1.191 / 2.021 | 1.423 / 2.202 | 114 / 226 | 4,87 | 191,8 / 210,3 / 122,9 |

ORT sẵn sàng sớm hơn ở 7/10 cặp. Lần khởi tạo đầu của ORT cũng chậm nhất. Riêng việc nạp ASR mất 1.436 ms, gồm 1.322 ms CPU luồng và 111 ms chờ lịch, so với trung vị 634 ms thời gian nạp ASR. Bộ đếm đọc vật lý trong Android vẫn bằng 0 KiB ở cả bước xác minh và bước nạp của 20 lượt. Thời gian kiểm tra tệp trung vị 402 ms ở ONNX và 424 ms ở ORT. Tiếp tục đối chiếu SHA-256 ở từng lần nạp. Không bỏ kiểm tra để giảm thời gian.

[Sáu lần đo lại với 48 đoạn FLEURS](M1-long-n.csv) đều trượt ngưỡng PSS đỉnh 300 MiB. ONNX đạt 314,4 / 320,7 / 316,8 MiB và ORT đạt 308,2 / 309,0 / 314,0 MiB. Lượng bộ nhớ native đã cấp phát lớn nhất ghi nhận ở từng lô là 262,5 và 258,0 MiB, trong khi Java dùng tối đa 16,8 MiB. Đây là các bộ đếm khác nhau, không cộng hai số để tính PSS.

### Giảm RAM của ASR

[Sherpa-ONNX 1.13.8](https://github.com/k2-fsa/sherpa-onnx/blob/v1.13.8/sherpa-onnx/csrc/session.cc#L172-L187) cho phép tắt vùng nhớ mà ONNX Runtime cấp phát để dùng lại trên CPU. Bản O đặt `EnableCpuMemArena=0` khi tạo ASR offline ở đường tích hợp và luồng đánh thức. [Mã tạo phiên](../app/src/main/java/com/signapse/drive/lab/Benchmark.kt) dùng tệp riêng do Lab tạo với nội dung cố định, xóa ngay sau khởi tạo. Cờ [NoArena](README.md#tách-bộ-nhớ-native-của-asr) chỉ áp dụng cho APK giả lập. SHA-256 của O là `3955ef47a69fa503509f116995b648c4b2e5dd75e161c6a12c3fee536fb72a86`.

Mỗi cặp so cùng model, đầu vào, cấu hình một luồng và firmware. So từng mã ca của 288 lượt lời dài và 720 lượt validation giữa N và O. Không thay đổi số đoạn VAD, số lỗi từ, kết quả đúng/sai hay quyết định ở cả 1.008 cặp. Số lỗi từ bằng nhau chưa khẳng định văn bản giống nhau ở các ca sai.

| 48 đoạn FLEURS | PSS lớn nhất sau từng câu, 3 lượt (MiB) | Trung vị đỉnh native (MiB) | Trung vị PSS sau nhả (MiB) | Trung vị CPU xử lý 48 đoạn (s) |
|---|---|---:|---:|---:|
| [N, ONNX](M1-long-n.csv) | 314,4 / 320,7 / 316,8 | 262,5 | 126,8 | 18,89 |
| [O, ONNX](M1-long-o.csv) | 208,4 / 208,8 / 209,6 | 132,2 | 123,9 | 22,07 |
| N, ORT | 308,2 / 309,0 / 314,0 | 258,0 | 119,1 | 18,92 |
| O, ORT | 203,9 / 203,7 / 204,0 | 126,5 | 115,9 | 21,44 |

Trên ONNX, trung vị đỉnh PSS lấy sau câu giảm 34,1% và CPU xử lý tăng 16,9%. Trên ORT hai mức thay đổi tương ứng là −34,0% và +13,3%. Bộ cấp phát native giữ ít bộ nhớ hơn giữa các lượt. Vẫn cần kiểm tra đỉnh trong lúc tạo model và trong một lần giải mã.

| [O, 10 lượt validation](M1-load-o.csv) | Sẵn sàng p50 / p95 (ms) | Sẵn sàng + câu đầu p50 / p95 (ms) | 350 câu ấm p50 / p95 (ms) | CPU 36 câu p50 (s) | PSS đầu / đỉnh sau câu / sau nhả (MiB) |
|---|---:|---:|---:|---:|---:|
| ONNX Extended | 1.309 / 1.936 | 1.516 / 2.130 | 111 / 223 | 4,87 | 196,7 / 206,8 / 128,0 |
| ORT | 1.106 / 1.585 | 1.299 / 1.984 | 112 / 227 | 4,87 | 191,6 / 202,5 / 122,4 |

[Thống kê O](M1-timing-o.csv) vẫn đúng 10/15 lệnh trong mỗi lô. So với N, CPU các câu ngắn của ONNX chỉ tăng 0,5%, nhưng PSS ngay sau nhả tăng từ 116,0 lên 128,0 MiB. Đỉnh sau câu giảm 9,4 MiB. P95 nạp model đi theo hai hướng khác nhau giữa hai định dạng. Lúc nạp chậm nhất của ONNX, hai bước kiểm tra và khởi tạo chiếm 1.397 ms CPU, 223 ms chờ lịch, 0 KiB đọc vật lý. Các lần đo N và O chạy thành hai đợt. Không dùng chênh lệch p95 ngắn hạn để kết luận bộ cấp phát đã làm hết biến động.
