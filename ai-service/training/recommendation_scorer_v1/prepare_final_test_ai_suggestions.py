"""Prepare grounded AI pre-suggestions for the 100-pair independent Final-Test review.

STRICT SAFETY RULES:
1. Never auto-fill human ground truth (`human_label_0_1_2` remains blank / null).
2. Never set `human_verified = True` or auto-confirm any sample.
3. Keep all original IDs (`pair_id`) and exact 1..100 ordering intact.
4. Only use visually inspected product photos + real metadata + ANNOTATION_GUIDELINES_FINAL_TEST_VI.md.
5. Flag uncertain items honestly (`uncertain`) rather than guessing on incomplete visual evidence.
6. Never modify Train, Validation, Legacy Test, checkpoints, or production DB.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any

from PIL import Image

AI_ROOT = Path(__file__).resolve().parents[2]
CANDIDATES_DIR = (
    AI_ROOT
    / "datasets"
    / "recommendation_body_shape_v2_clean_20261110"
    / "final_test_candidates"
)
BACKUP_DIR = CANDIDATES_DIR / "backups_pre_ai_assist_20261112"

# Grounded per-(article_id, body_shape) evaluations verified by inspecting both
# `final_test_products_20.json` metadata and actual image files in `images/*.jpg`,
# strictly aligned with `ANNOTATION_GUIDELINES_FINAL_TEST_VI.md`.
SUGGESTIONS_BY_KEY: dict[tuple[str, str], dict[str, Any]] = {
    # 1. 0859056001 - CE Le Grand Bleu dress (Beige mosaic maxi dress, high collar, wide raglan balloon sleeves, wide sewn-on tie belt)
    ("0859056001", "apple"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Cổ đứng cao kín, thân trên nhún nhiều vải kết hợp đai buộc bản rộng ngang eo và họa tiết sáng toàn thân làm phần bụng ngực trông đầy đặn hơn.",
    },
    ("0859056001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đai thắt làm rõ vòng eo thon, tay raglan phồng rũ cân đối cho vai hẹp và tùng váy dài chấm gót suông rũ che gọn hông đùi.",
    },
    ("0859056001", "hourglass"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Đai thắt eo bản rộng định hình được vòng 2, nhưng cổ đứng kín và tay raglan phồng rộng khá nhiều vải khiến tổng thể hơi nặng phần trên.",
    },
    ("0859056001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đai thắt eo bản rộng kết hợp độ rũ phồng thân trên và tay raglan giúp tạo rõ đường cong thắt eo - nở tùng cho dáng thẳng.",
    },
    ("0859056001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Tay raglan không đệm vai giúp vai đỡ vuông cứng và tùng váy dài cân nhẹ thân dưới, nhưng cổ đứng cao kín cùng ống tay phồng rộng lại tăng độ dày thân trên.",
    },
    # 2. 0805473001 - Celeste Shirt Dress (Black denim calf-length shirt dress, grandad collar, button front, detachable waist belt, A-line skirt w/ patch pockets)
    ("0805473001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Gam denim đen tối gọn và hàng cúc dọc giúp kéo dài vóc dáng, nhưng cổ tàu kín cùng dây đai thắt eo có thể nhấn lộ vòng 2 nếu buộc chặt.",
    },
    ("0805473001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Màu đen tối và tùng váy dài ngang bắp chân hơi xòe chữ A che gọn hông đùi, kết hợp đai thắt làm nổi bật vòng eo nhỏ.",
    },
    ("0805473001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đường cắt đứng phom ở ngực cùng đai thắt lưng chiết rõ vòng eo và dáng chữ A cân đối tỷ lệ cơ thể.",
    },
    ("0805473001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Chất liệu denim cấu trúc đứng kết hợp chiết eo có đai thắt và túi hộp tạo khối giúp định hình đường cong rõ nét.",
    },
    ("0805473001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Màu đen làm dịu phần thân trên và tùng chữ A kèm hai túi đắp thân dưới cân đối hông hẹp, nhưng cổ tàu khép kín làm vùng cổ vai kém mở thoáng.",
    },
    # 3. 0738556001 - SC DESERT dress (White short wide cotton dress, V-neck w/ drawstring, cap sleeves, drop-waist seam at hips w/ multi-layered flared skirt)
    ("0738556001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V thoáng ngực và dáng ngắn tôn chân thon, nhưng sắc trắng tinh cùng phần hạ eo xếp nhiều tầng phồng dễ khiến tổng thể trông tròn to hơn.",
    },
    ("0738556001", "pear"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Đường cắt hạ eo ngay ngang hông kết hợp chân váy trắng xếp nhiều tầng tạo thêm bề ngang tập trung đúng vùng hông đùi cần che.",
    },
    ("0738556001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Phom đầm suông rộng hạ eo không có chiết eo làm mất hoàn toàn vòng eo thắt tự nhiên của dáng Đồng Hồ Cát.",
    },
    ("0738556001", "rectangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "medium",
        "ai_explanation": "Thân trên may suông thẳng không có điểm nhấn eo kết hợp hạ eo ngang hông khiến tỷ lệ cơ thể trông thẳng và thiếu đường cong eo.",
    },
    ("0738556001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ V và chân váy xếp tầng xòe rộng tạo độ nở cân bằng rất tốt cho hông nhỏ, nhưng sắc trắng cùng tay hến ngang mép vai hơi làm rộng vai trên.",
    },
    # 4. 0808736001 - Magenta (Short dress, deep black vertical center V-panel, white-black patterned sides & long puff sleeves, elasticated waist, flared skirt)
    ("0808736001", "apple"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V sâu kết hợp mảng màu đen trơn chạy dọc giữa thân tạo hiệu ứng thu gọn phần ngực bụng rõ rệt, đồng thời dáng ngắn khoe chân thon.",
    },
    ("0808736001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Tay dài hơi phồng và họa tiết sáng hai bên vai tay thu hút ánh nhìn lên thân trên, eo bo chun gọn và tùng chữ A tối giữa giúp che hông tự nhiên.",
    },
    ("0808736001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V thanh thoát, đường bo chun chiết eo rõ ràng và chân váy xòe chữ A vừa phải tôn trọn tỷ lệ cân đối ngực - eo - hông.",
    },
    ("0808736001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đường chiết chun tạo điểm thắt eo kết hợp họa tiết đặt hai bên sườn và tùng váy xòe nhẹ giúp tạo đường cong rõ rệt.",
    },
    ("0808736001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ V sâu với mảng đen giữa thân giúp thu gọn trung tâm ngực, nhưng tay áo dài hơi phồng phủ họa tiết sáng ở hai bên vai tay dễ tăng độ ngang thân trên.",
    },
    # 5. 0766683003 - Willie dress (Light yellow ankle-length paisley dress, deep V-neck, button placket, dropped shoulders, wide sleeves, tie belt, tiered skirt)
    ("0766683003", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V sâu và hàng nút dọc giúp kéo dài thân trên, nhưng nền vàng sáng họa tiết toàn thân kết hợp dây đai buộc ngang eo cần nới nhẹ để tránh lộ vòng 2.",
    },
    ("0766683003", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đai buộc tôn vòng eo gọn gàng kết hợp tùng váy dài mắt cá xòe rũ chất liệu viscose giúp che khuyết điểm hông đùi rất tốt.",
    },
    ("0766683003", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V tôn phần trên cân đối, dây đai chiết eo rõ nét cùng chất vải viscose mềm rũ giúp khoe trọn đường cong cơ thể.",
    },
    ("0766683003", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Dây đai thắt eo kết hợp phần chân váy xòe rũ xếp tầng nhẹ tạo rõ tỷ lệ thắt eo và đường cong nữ tính cho dáng thẳng.",
    },
    ("0766683003", "inverted_triangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ V mở sâu làm dịu vai ngực và phần chân váy dài có mật độ hoa văn dày hơn ở nửa dưới giúp kéo trọng tâm thị giác xuống dưới cân bằng vai rộng.",
    },
    # 6. 0613548001 - CE Begonia shirt (Dark blue airy blouse, high stand-up frilled collar, narrow keyhole opening, front pin-tucks, wide puff sleeves, straight hem)
    ("0613548001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Tông xanh đậm và đường ly tăm dọc giữa ngực hỗ trợ kéo dài mắt nhìn, nhưng cổ đứng có bèo cao kín kết hợp tay áo phồng rộng dễ làm nửa trên trông đầy hơn.",
    },
    ("0613548001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ cao diềm bèo, xếp ly ngực và tay áo phồng rất rộng tạo điểm nhấn mạnh cho thân trên, cân bằng hoàn hảo với vai hẹp - hông nở.",
    },
    ("0613548001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Cổ đứng cao kín mít, tay quá bồng rộng và thân áo cắt suông nhiều vải không chiết eo dễ giấu mất vòng eo thắt của Đồng Hồ Cát.",
    },
    ("0613548001", "rectangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "high",
        "ai_explanation": "Tay phồng và xếp ly dọc ngực giúp tăng chi tiết khối cho thân trên, nhưng thân áo suông thẳng không chiết eo nên cần sơ vin khi phối đồ.",
    },
    ("0613548001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Cổ đứng cao bít kín kết hợp tay áo phồng rộng nhiều vải mở rộng đáng kể phần vai và cánh tay, gây mất cân đối cho Tam Giác Ngược.",
    },
    # 7. 0912105001 - SC CHRISTINA Blouse (Crisp white straight-cut poplin shirt, buttoned pointed collar, dramatic pleated/ruffled puff sleeves)
    ("0912105001", "apple"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Màu trắng sáng kết hợp cổ sơ mi cài kín, thân poplin cứng phom thẳng và tay bồng bèo to bản làm thân trên dáng Quả Táo trông dày nặng hơn.",
    },
    ("0912105001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Màu trắng nổi bật kết hợp thiết kế tay phồng xếp bèo ấn tượng giúp mở rộng bề ngang vai trên, cân đối hiệu quả với phần hông nở.",
    },
    ("0912105001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Thân áo cắt thẳng vuông vức không có chiết eo trên nền vải poplin đứng phom cùng tay áo bồng quá khổ làm mất hẳn đường cong đồng hồ cát.",
    },
    ("0912105001", "rectangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "high",
        "ai_explanation": "Phần tay áo phồng có bèo tạo điểm nhấn khối ấn tượng, nhưng thân áo cắt thẳng suông cứng không chiết eo nên dáng Chữ Nhật cần sơ vin gọn để định hình eo.",
    },
    ("0912105001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Tay bồng phồng lớn kèm xếp ly và bèo nhún chạy dọc cầu vai trên nền trắng sáng phóng đại rõ rệt chiều ngang vai ngực của Tam Giác Ngược.",
    },
    # 8. 0735625002 - Lulu Blouse (White lustrous cupro wrapover blouse, deep V-neck w/ collar, waist elastic + side twist knot, asymmetric wrap hem)
    ("0735625002", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V vạt chéo rũ giúp phần ngực cổ thanh thoát, nhưng nút xoắn vải nhún lệch ngang vòng eo trên nền vải trắng bóng nhẹ có thể nhấn nhẹ vào vùng bụng.",
    },
    ("0735625002", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Tông trắng sáng cùng cổ V vạt chéo thu hút mắt lên thân trên, kết hợp đường chun chiết eo rõ nét tôn vòng eo thon của dáng Quả Lê.",
    },
    ("0735625002", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V vạt đắp chéo mềm mại, chiết eo gọn kèm nút xoắn nhẹ làm nổi bật vòng 2 thon thả và đường cong tự nhiên.",
    },
    ("0735625002", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Thiết kế vạt chéo, chiết eo có nút xoắn lệch và gấu áo xẻ bất đối xứng tạo ảo giác đường cong eo-hông rất tốt cho dáng thẳng.",
    },
    ("0735625002", "inverted_triangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V sâu cùng vạt chéo và tay áo suông trơn mềm mại giúp giảm bề ngang vai, trong khi nút xoắn lệch eo và tà xéo hướng mắt xuống dưới.",
    },
    # 9. 0631607001 - W Lewis top EQ (Off-white striped blouse; photo ONLY shows back view! Front collar/placket/drape unobservable)
    ("0631607001", "apple"): {
        "ai_suggested_label": "uncertain",
        "ai_confidence": "uncertain",
        "ai_explanation": "Chưa đủ cơ sở hình ảnh: ảnh gốc chỉ chụp mặt sau (có dây rút gấu sau và vai trễ), không quan sát được mặt trước (độ mở cổ áo, hàng nút che và độ rủ ngang ngực bụng) nên đánh dấu uncertain để người duyệt kiểm tra.",
    },
    ("0631607001", "pear"): {
        "ai_suggested_label": "uncertain",
        "ai_confidence": "uncertain",
        "ai_explanation": "Chưa đủ cơ sở hình ảnh: ảnh gốc chỉ chụp mặt sau với gấu rút dây túm nhẹ, không thấy rõ thiết kế cổ áo và tỷ lệ mặt trước khi sơ vin/buông gấu đối với dáng Quả Lê.",
    },
    ("0631607001", "hourglass"): {
        "ai_suggested_label": "uncertain",
        "ai_confidence": "uncertain",
        "ai_explanation": "Chưa đủ cơ sở hình ảnh: thiếu ảnh mặt trước để kiểm chứng độ mở cổ áo và mức độ ôm/thụng ở eo khi dây rút phía sau được thắt đối với dáng Đồng Hồ Cát.",
    },
    ("0631607001", "rectangle"): {
        "ai_suggested_label": "uncertain",
        "ai_confidence": "uncertain",
        "ai_explanation": "Chưa đủ cơ sở hình ảnh: ảnh chỉ hiển thị mặt lưng áo nên chưa rõ hiệu ứng tạo eo hay cắt thẳng ở thân trước cho dáng Hình Chữ Nhật.",
    },
    ("0631607001", "inverted_triangle"): {
        "ai_suggested_label": "uncertain",
        "ai_confidence": "uncertain",
        "ai_explanation": "Chưa đủ cơ sở hình ảnh: không nhìn thấy phần cổ áo và vai thân trước trong ảnh gốc để đánh giá liệu cổ áo mở chữ V hay khép kín với Tam Giác Ngược.",
    },
    # 10. 0865374001 - Daisy (White cotton seersucker wrapover blouse, deep V-neck, short puff sleeves, tie belt at waist, flared peplum)
    ("0865374001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V vạt đắp chéo giúp thon phần cổ ngực, nhưng nút thắt nơ to ngang eo cùng tùng peplum trắng xòe quanh bụng dưới dễ tăng cảm giác đầy vòng 2.",
    },
    ("0865374001", "pear"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Tuy có tay ngắn hơi bồng, phần tùng peplum xòe phồng màu trắng nằm đúng ngang hông trên lại trực tiếp cộng thêm bề ngang cho vùng hông nở của dáng Quả Lê.",
    },
    ("0865374001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Vạt đắp chéo cổ V, dây nơ chiết eo sâu và phần xòe peplum nhẹ tạo tỷ lệ đồng hồ cát chuẩn mực, tôn vòng eo nhỏ rõ rệt.",
    },
    ("0865374001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Kết hợp hoàn chỉnh tay phồng nhẹ, dây nơ thắt eo và tùng peplum xòe giúp tạo đường cong rõ rệt cả vai lẫn eo-hông cho dáng Hình Chữ Nhật.",
    },
    ("0865374001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V sâu và tùng xòe peplum tạo độ cân bằng nhẹ xuống phần hông, nhưng tay ngắn hơi bồng trên nền vải trắng cũng làm tăng nhẹ bề rộng bắp tay và vai.",
    },
    # 11. 0811184001 - PC Tina Turner (Metadata: Trousers / Photo & desc: dark green jacquard short playsuit w/ deep V wrapover front, waist ties, long slightly puff sleeves)
    ("0811184001", "apple"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V vạt chéo sâu trên nền xanh rêu tối làm gọn thân trên, trong khi dáng quần short liền thân (lưu ý ảnh thật là playsuit ngắn dù metadata ghi Trousers) giúp khoe đôi chân thon.",
    },
    ("0811184001", "pear"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Nền màu tối, thiết kế vạt chéo chiết eo lệch tôn vòng 2 và nhún nhẹ cầu vai khá hợp, nhưng dáng short ngắn (playsuit trong ảnh) làm lộ phần đùi nở nên hợp ở mức trung tính.",
    },
    ("0811184001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V sâu vạt đắp chéo và dây buộc chiết eo rõ nét tạo tỷ lệ cân đối, tôn vòng eo nhỏ và đường cong tự nhiên của Đồng Hồ Cát.",
    },
    ("0811184001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V đắp chéo kết hợp dây buộc lệch tạo điểm thắt eo cùng dáng quần short hơi xòe giúp kiến tạo đường cong eo-hông rõ nét.",
    },
    ("0811184001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V sâu giúp thanh thoát phần ngực cổ, nhưng nhún nhẹ ở vai và dáng short ngắn (playsuit trong ảnh thật) ít tạo khối cân bằng thị giác cho hông chân hẹp.",
    },
    # 12. 0745416001 - Cinnamon jumpsuit (Light blush crinkled satin jumpsuit, deep V-neck, smocked shoulders, short ruffled puff sleeves, high elastic waist, straight wide legs)
    ("0745416001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ V sâu mở thoáng vùng cổ ngực, nhưng chất satin sáng có độ bóng nhẹ và đường chun eo cao dễ nhấn sự chú ý vào phần thân giữa của dáng Quả Táo.",
    },
    ("0745416001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Vai nhún kèm tay bồng ngắn viền bèo giúp mở rộng thân trên, cạp eo cao tôn vòng 2 thon và ống quần dài rộng rũ che toàn bộ hông đùi.",
    },
    ("0745416001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ chữ V, cạp chun định hình vòng eo cao rõ ràng và ống quần satin rũ thẳng kéo dài đôi chân, tôn trọn vóc dáng cân đối.",
    },
    ("0745416001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Tay bèo nhún tạo điểm nhấn vai ngực kết hợp đường chiết eo cao và ống quần suông rộng tạo đường cong cân xứng cho dáng thẳng.",
    },
    ("0745416001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ V sâu và ống quần rộng dài rất tốt để cân bằng thân dưới, nhưng phần vai nhún chun kết hợp tay ngắn phồng bèo lại tăng thêm độ ngang vùng vai trên.",
    },
    # 13. 0751674001 - Ocean jumpsuit (Black jersey crêpe jumpsuit, Mama cut, V-neck, sleeveless, drop tie below tummy, tapered legs)
    ("0751674001", "apple"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Màu đen trơn, cổ V và phần thân trên rũ nhẹ buộc dây dưới bụng (thiết kế chừa khoảng bụng dòng Mama) giúp giấu vòng 2 khéo léo, đồng thời ống quần thu côn tôn đôi chân thon.",
    },
    ("0751674001", "pear"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Đường thắt hạ eo nằm ngang dưới bụng kết hợp ống quần thu côn nhỏ dần xuống cổ chân dễ làm nổi rõ độ chênh lệch chiều ngang vùng hông đùi của dáng Quả Lê.",
    },
    ("0751674001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Phom áo rũ thụng với dây thắt hạ thấp dưới eo thật làm che khuất vòng eo thắt tự nhiên và tỷ lệ cân đối của dáng Đồng Hồ Cát.",
    },
    ("0751674001", "rectangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Dáng suông rũ hạ eo thấp không tạo điểm nhấn thắt eo rõ rệt, đồng thời ống quần thu nhỏ không bổ sung đường cong cho phần hông của dáng Chữ Nhật.",
    },
    ("0751674001", "inverted_triangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Sắc đen và cổ V với tay cụt gọn giúp giảm độ thô của vai, nhưng ống quần thu côn dần về cổ chân chưa đủ độ rộng cân bằng cho thân dưới nhỏ.",
    },
    # 14. 0710368001 - Martini jumpsuit (Black woven jumpsuit, deep V wrapover front, smooth straight long sleeves, waist tie belt, straight wide legs)
    ("0710368001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Màu đen trơn và cổ V vạt đắp chéo tạo trục dọc thu gọn phần trên rất tốt, tuy nhiên dây buộc ngang eo và ống quần dài che chân đòi hỏi điều chỉnh đai vừa phải cho vòng 2.",
    },
    ("0710368001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Đường chiết eo có đai thắt gọn vòng 2 kết hợp ống quần dài suông rộng màu đen giúp che kín khuyết điểm hông đùi nở rất hiệu quả.",
    },
    ("0710368001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V vạt đắp chéo thanh lịch, dây đai chiết eo rõ nét và ống quần suông thẳng dài tôn trọn tỷ lệ cân đối của dáng Đồng Hồ Cát.",
    },
    ("0710368001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Thiết kế vạt chéo ngực kết hợp dây đai buộc định hình vòng eo và ống quần rộng dài giúp tạo rõ hình khối đường cong cho dáng Hình Chữ Nhật.",
    },
    ("0710368001", "inverted_triangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ chữ V vạt chéo sâu cùng tay trơn không phồng vai làm dịu bề ngang vai, trong khi ống quần suông rộng tạo sự cân đối hài hòa cho thân dưới.",
    },
    # 15. 0574675001 - The Best Of Both Worlds (Black satin jumpsuit, deep V draped wrapover, wide prominent waist bow belt, buttoned long sleeves, wide straight legs)
    ("0574675001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V vạt chéo trên nền đen tạo độ gọn thân trên, nhưng chiếc đai thắt nơ bản to nổi bật giữa eo trên nền satin bóng dễ thu hút ánh nhìn vào vùng bụng.",
    },
    ("0574675001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Dây đai bản lớn nhấn vòng eo thon nhỏ sắc nét kết hợp ống quần satin dài rộng tối màu giúp che khuyết điểm hông đùi và kéo dài chân hiệu quả.",
    },
    ("0574675001", "hourglass"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V vạt chéo rũ mềm, nơ đai nhấn sâu vòng eo thắt và ống quần palazzo rộng tạo tổng thể đường cong cân đối chuẩn mực.",
    },
    ("0574675001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Điểm nhấn nơ đai eo bản rộng cùng các nếp rũ ở ngực và ống quần suông rộng tạo ảo giác vòng eo thắt và đường cong hông rõ nét.",
    },
    ("0574675001", "inverted_triangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Cổ V vạt chéo sâu kết hợp tay trơn mềm không độn vai giúp làm gọn bề ngang vai, đồng thời ống quần rộng suông thẳng giúp cân bằng thân dưới.",
    },
    # 16. 0804580001 - Aladdin Parka (Beige wide straight-cut parka w/ hood, dropped shoulders, wide sleeves, concealed elastic waist & hem drawstring)
    ("0804580001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Phom áo suông rộng rũ dài qua hông giúp che vòng 2 tốt khi mặc mở hoặc thả lỏng, nhưng cổ mũ lớn đóng kín và màu be sáng hơi tăng độ dày thân trên.",
    },
    ("0804580001", "pear"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Chiều dài áo trùm qua hông giúp che phủ vùng đùi mông cho dáng Quả Lê và có dây rút eo, nhưng thiết kế vai trễ rộng phom suông ít làm gọn dáng.",
    },
    ("0804580001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Kiểu parka rộng thẳng với cầu vai trễ và thân nhiều vải che khuất vòng eo thắt và làm mất tỷ lệ đường cong của dáng Đồng Hồ Cát.",
    },
    ("0804580001", "rectangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Dây rút chun ẩn bên trong cho phép tạo nhẹ đường chia eo, nhưng tổng thể phom áo gió rộng thẳng vẫn hơi thô, chỉ ở mức trung tính.",
    },
    ("0804580001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "medium",
        "ai_explanation": "Phần mũ lớn dày quanh cổ vai, cầu vai trễ rộng trên nền màu sáng kết hợp dây rút thu nhẹ ở gấu khiến phần trên trông đồ sộ hơn thân dưới.",
    },
    # 17. 0876819002 - Merry Kaftan (Light yellow floral calf-length kaftan, contrasting beige vertical V-panel down front, very wide 3/4 puff sleeves, straight cut)
    ("0876819002", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Nẹp cổ V xẻ sâu kéo thẳng dọc giữa thân giúp tạo đường chia mảnh mai và phom buông che bụng, nhưng sắc vàng sáng cùng tay lửng phồng to làm bề ngang trên trông rộng.",
    },
    ("0876819002", "pear"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Cổ chữ V và ống tay lửng phồng rộng tăng điểm nhấn thân trên kết hợp vạt dài qua bắp chân che hông đùi, nhưng phom kaftan thẳng thiếu phần nhấn eo thon gọn.",
    },
    ("0876819002", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Phom áo choàng kaftan suông thẳng từ vai xuống bắp chân hoàn toàn không chiết eo cùng tay phồng rộng giấu nhẹm vòng eo đồng hồ cát.",
    },
    ("0876819002", "rectangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Thiết kế cắt thẳng đứng hình hộp dài suốt thân không có bất kỳ điểm chiết eo nào khiến dáng Hình Chữ Nhật trông thẳng tuột.",
    },
    ("0876819002", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Tay áo lửng 3/4 phồng rất to rộng kết hợp nền vàng hoa sáng chói làm tăng mạnh bề ngang vai và bắp tay của dáng Tam Giác Ngược.",
    },
    # 18. 0613703001 - Flick printed robe (Dark blue busy small floral robe jacket, collar, dropped shoulders, wide blouson puff sleeves w/ cuffs, detachable waist tie belt)
    ("0613703001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Nền xanh navy tối chất liệu rũ mềm có thể tháo đai mặc khoác suông che bụng, nhưng nếu buộc đai kèm họa tiết hoa dày toàn thân và tay phồng dễ làm giữa thân hơi đầy.",
    },
    ("0613703001", "pear"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Tay áo blouson phồng rộng thu hút chú ý lên nửa trên kết hợp đai thắt làm nổi bật vòng eo nhỏ và tà áo tối màu phủ che nhẹ phần hông trên.",
    },
    ("0613703001", "hourglass"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Đai thắt giúp giữ lại được điểm eo của dáng Đồng Hồ Cát, nhưng cầu vai trễ và tay áo rộng nhiều vải khiến phần trên hơi phồng lớn hơn tỷ lệ cân đối.",
    },
    ("0613703001", "rectangle"): {
        "ai_suggested_label": 2,
        "ai_confidence": "high",
        "ai_explanation": "Dây đai thắt eo rõ rệt kết hợp phần tay áo phồng rộng và vạt áo hơi xòe bên dưới giúp tạo ảo giác thắt eo và đường cong hiệu quả.",
    },
    ("0613703001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Cầu vai trễ rộng kết hợp tay áo blouson phồng rất nhiều vải cùng họa tiết hoa nổi bật dày đặc làm nửa thân trên trông to và nặng nề hơn hẳn.",
    },
    # 19. 0849931001 - AK Lilly jacket (Light blue washed denim cropped blouson jacket, dropped shoulders, boxy body, 2 large front pockets at midriff, gathered elastic hem)
    ("0849931001", "apple"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Chất liệu denim xanh nhạt dày cứng kết hợp gấu bo chun túm chặt ngay vòng eo và hai túi hộp to ngang bụng sẽ làm vòng 2 của dáng Quả Táo trông to hơn rõ rệt.",
    },
    ("0849931001", "pear"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Màu denim sáng cùng chiều dài lửng ngang eo giúp kéo ánh nhìn lên thân trên, nhưng hai túi hộp vuông lớn sát gấu bo chun ở hông trên cũng hơi làm rộng vùng hông trên.",
    },
    ("0849931001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Phom áo khoác denim hộp rộng thùng thình với vai trễ và túi hộp lớn che kín tỷ lệ eo thắt và làm mất đường cong của dáng Đồng Hồ Cát.",
    },
    ("0849931001", "rectangle"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Độ dài áo lửng bo chun giúp phân chia tỷ lệ thân trên khi phối cùng quần/váy cạp cao, tuy phom áo rộng hình hộp chưa thật sự tạo đường cong.",
    },
    ("0849931001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Chất liệu denim sáng dày, cầu vai trễ rộng tạo khối vuông trên vai kết hợp gấu bo chun thu gọn lại ở dưới làm nổi rõ thế vai rộng - hông hẹp.",
    },
    # 20. 0903315001 - DIV+ Grunge (Dark grey Kangol x H&M oversized quilted twill shacket, boxy straight cut below hip, 2 chest pockets w/ logo, dropped shoulders)
    ("0903315001", "apple"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Tông xám than tối và dáng dài trùm qua bụng giúp che vòng 2 khi mặc khoác ngoài, nhưng chất twill trần bông dày và túi ngực to làm thân trên trông dày hơn.",
    },
    ("0903315001", "pear"): {
        "ai_suggested_label": 1,
        "ai_confidence": "medium",
        "ai_explanation": "Hai túi hộp kèm logo nổi bật ở ngực giúp mở rộng ánh nhìn lên thân trên và vạt dài tối màu che hông, nhưng phom oversized suông thẳng lại che mất vòng eo nhỏ.",
    },
    ("0903315001", "hourglass"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Áo khoác phom oversized hộp vuông dày dặn với lớp trần bông hoàn toàn không có chiết eo làm mất đường cong và khiến dáng Đồng Hồ Cát trông nặng nề.",
    },
    ("0903315001", "rectangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Phom áo hộp cắt thẳng đứng cứng cáp không có chi tiết thắt eo khiến vóc dáng Hình Chữ Nhật trông thẳng và vuông hơn.",
    },
    ("0903315001", "inverted_triangle"): {
        "ai_suggested_label": 0,
        "ai_confidence": "high",
        "ai_explanation": "Cầu vai trễ rộng kết hợp chất vải twill trần bông dày và hai túi nắp lớn trước ngực càng tăng trọng lượng thị giác lên vùng vai ngực của Tam Giác Ngược.",
    },
}


def generate() -> dict[str, Any]:
    """Generate AI suggestion outputs while strictly keeping human ground truth blank."""
    backup_csv = BACKUP_DIR / "final_test_review_form.csv"
    backup_pairs = BACKUP_DIR / "final_test_pairs_100.json"
    products_path = CANDIDATES_DIR / "final_test_products_20.json"

    with backup_csv.open("r", encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    with backup_pairs.open("r", encoding="utf-8") as f:
        pairs = json.load(f)
    with products_path.open("r", encoding="utf-8") as f:
        products = json.load(f)

    if len(csv_rows) != 100 or len(pairs) != 100 or len(products) != 20:
        raise ValueError(
            f"Unexpected input counts: csv={len(csv_rows)}, pairs={len(pairs)}, products={len(products)}"
        )

    csv_ids = [r["pair_id"] for r in csv_rows]
    pair_ids = [r["pair_id"] for r in pairs]
    if csv_ids != pair_ids:
        raise ValueError("pair_id order mismatch between backup CSV and JSON")
    if len(set(csv_ids)) != 100:
        raise ValueError("Duplicate pair_id detected in inputs")

    # Verify all 20 product images exist and are decodable
    products_by_id = {p["article_id"]: p for p in products}
    for aid, prod in products_by_id.items():
        img_file = CANDIDATES_DIR / prod["image_path"]
        if not img_file.exists():
            raise FileNotFoundError(f"Missing image file: {img_file}")
        with Image.open(img_file) as im:
            im.verify()

    generated_at = dt.datetime.now(dt.timezone.utc).isoformat()
    ai_suggestions_list: list[dict[str, Any]] = []
    updated_pairs: list[dict[str, Any]] = []
    updated_csv_rows: list[dict[str, Any]] = []

    for idx, (c_row, p_row) in enumerate(zip(csv_rows, pairs)):
        aid = str(p_row["article_id"])
        shape = str(p_row["body_shape"])
        key = (aid, shape)
        if key not in SUGGESTIONS_BY_KEY:
            raise KeyError(f"Missing AI suggestion analysis for {key}")
        suggestion = SUGGESTIONS_BY_KEY[key]
        ai_label = suggestion["ai_suggested_label"]
        ai_conf = suggestion["ai_confidence"]
        ai_exp = suggestion["ai_explanation"]

        # Safety invariants: NEVER fill human ground truth or auto-verify
        assert p_row["suitability_label"] is None
        assert str(c_row.get("human_label_0_1_2", "")).strip() == ""

        ai_suggestions_list.append(
            {
                "order_index": idx,
                "pair_id": p_row["pair_id"],
                "article_id": aid,
                "prod_name": p_row["prod_name"],
                "macro_category": p_row["macro_category"],
                "product_type_name": p_row["product_type_name"],
                "colour_group_name": p_row["colour_group_name"],
                "body_shape": shape,
                "ai_suggested_label": ai_label,
                "ai_confidence": ai_conf,
                "ai_explanation": ai_exp,
                "ai_generated_at": generated_at,
                "ai_analysis_mode": "visual_photo_inspection_plus_metadata_plus_guidelines_vi",
            }
        )

        updated_pairs.append(
            {
                **p_row,
                "suitability_label": None,
                "human_label_0_1_2": None,
                "human_verified": False,
                "decision_status": "pending",
                "review_status": "pending",
                "label_source": "pending_human_review_with_ai_suggestion",
                "ai_suggested_label": ai_label,
                "ai_confidence": ai_conf,
                "ai_explanation": ai_exp,
                "ai_generated_at": generated_at,
                "draft_human_label": None,
            }
        )

        updated_csv_rows.append(
            {
                "pair_id": c_row["pair_id"],
                "article_id": c_row["article_id"],
                "prod_name": c_row["prod_name"],
                "macro_category": c_row["macro_category"],
                "product_type_name": c_row["product_type_name"],
                "colour_group_name": c_row["colour_group_name"],
                "body_shape": c_row["body_shape"],
                "ai_suggested_label": str(ai_label),
                "ai_confidence": ai_conf,
                "ai_explanation": ai_exp,
                "decision_status": "pending",
                "human_label_0_1_2": "",
                "human_verified": "false",
                "detail_desc": c_row["detail_desc"],
                "image_path": c_row["image_path"],
                "notes": c_row.get("notes", ""),
            }
        )

    # Write ai_suggestions_100.json
    counts = {
        "total": len(ai_suggestions_list),
        "label_0": sum(1 for x in ai_suggestions_list if x["ai_suggested_label"] == 0),
        "label_1": sum(1 for x in ai_suggestions_list if x["ai_suggested_label"] == 1),
        "label_2": sum(1 for x in ai_suggestions_list if x["ai_suggested_label"] == 2),
        "uncertain": sum(1 for x in ai_suggestions_list if x["ai_suggested_label"] == "uncertain"),
        "confidence_high": sum(1 for x in ai_suggestions_list if x["ai_confidence"] == "high"),
        "confidence_medium": sum(1 for x in ai_suggestions_list if x["ai_confidence"] == "medium"),
        "confidence_uncertain": sum(1 for x in ai_suggestions_list if x["ai_confidence"] == "uncertain"),
        "human_verified": 0,
        "human_label_filled": 0,
        "decision_status_pending": 100,
    }

    (CANDIDATES_DIR / "ai_suggestions_100.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "generated_at": generated_at,
                "guidelines_source": "ANNOTATION_GUIDELINES_FINAL_TEST_VI.md",
                "analysis_method": "Visual inspection of all 20 high-res garment images + metadata + styling guidelines",
                "summary": counts,
                "items": ai_suggestions_list,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Write updated final_test_pairs_100.json
    (CANDIDATES_DIR / "final_test_pairs_100.json").write_text(
        json.dumps(updated_pairs, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Write updated final_test_review_form.csv (UTF-8 BOM for clean Excel display)
    fieldnames = [
        "pair_id",
        "article_id",
        "prod_name",
        "macro_category",
        "product_type_name",
        "colour_group_name",
        "body_shape",
        "ai_suggested_label",
        "ai_confidence",
        "ai_explanation",
        "decision_status",
        "human_label_0_1_2",
        "human_verified",
        "detail_desc",
        "image_path",
        "notes",
    ]
    with (CANDIDATES_DIR / "final_test_review_form.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(updated_csv_rows)

    # Write initial audit log separating AI proposals from blank human confirmation state
    initial_audit = {
        "schema": "fashionai-final-test-audit-log-v1",
        "created_at": generated_at,
        "summary": counts,
        "entries": [
            {
                "event_id": "AUDIT_INIT_AI_PRE_SUGGESTIONS_001",
                "timestamp": generated_at,
                "actor": "ai_stylist_assistant",
                "action": "generated_ai_pre_suggestions",
                "total_items": 100,
                "uncertain_items": [
                    x["pair_id"]
                    for x in ai_suggestions_list
                    if x["ai_suggested_label"] == "uncertain"
                ],
                "human_verified_count": 0,
                "human_labels_modified": 0,
                "note": "Generated read-only AI pre-suggestions based on visual garment inspection & metadata. All human_label_0_1_2 remain blank and human_verified=false.",
            }
        ],
    }
    (CANDIDATES_DIR / "final_test_audit_log_initial.json").write_text(
        json.dumps(initial_audit, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return counts


if __name__ == "__main__":
    summary = generate()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
