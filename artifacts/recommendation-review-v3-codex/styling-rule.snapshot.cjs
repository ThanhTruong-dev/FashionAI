function evaluateStylingInBrowser(product) {
      const text = `${product.product_name || ''} ${product.product_type || ''} ${product.garment_group || ''} ${product.detail_desc || ''}`.toLowerCase();

      const isJumpsuit = text.includes('jumpsuit') || text.includes('boilersuit');
      const isDress = (text.includes('dress') || (product.product_type || '').toLowerCase().includes('dress')) && !isJumpsuit;
      const isOuterwear = ['jacket', 'coat', 'trench', 'overshirt', 'shacket'].some(k => text.includes(k));
      const isBottom = ['trouser', 'trousers', 'skirt', 'shorts', 'pants', 'bermuda'].some(k => text.includes(k)) && !isJumpsuit && !isOuterwear;
      const isTop = ['blouse', 'shirt', 'top', 't-shirt', 'sweater', 'cardigan', 'vest'].some(k => text.includes(k)) && !isDress && !isBottom && !isOuterwear && !isJumpsuit;

      const vNeck = ['v-neck', 'v neck', 'wrapover', 'wrap front', 'wrap dress', 'deep v'].some(k => text.includes(k));
      const boatNeck = ['boat neck', 'boat-neck', 'off-the-shoulder', 'off the shoulder', 'bardot', 'wide neck'].some(k => text.includes(k));
      const turtleneck = ['turtle', 'turtleneck', 'high collar', 'stand-up collar', 'polo neck'].some(k => text.includes(k));
      const puffSleeves = ['puff sleeve', 'puff-sleeve', 'balloon sleeve', 'gathered sleeve', 'puffed'].some(k => text.includes(k));
      const wrap = ['wrapover', 'wrap dress', 'wrap front', 'wrap blouse', 'wrap'].some(k => text.includes(k));
      const belted = ['tie belt', 'fabric belt', 'waist belt', 'drawstring waist', 'belt'].some(k => text.includes(k));
      const fittedWaist = ['fitted waist', 'waist seam', 'elasticated waist', 'cinched', 'paperbag'].some(k => text.includes(k));
      const peplum = text.includes('peplum');
      const aLine = ['a-line', 'flared', 'gently flared', 'softly draping'].some(k => text.includes(k));
      const pleated = ['pleat', 'pleated', 'pleats'].some(k => text.includes(k));
      const pencil = ['pencil', 'bodycon', 'close-fitting'].some(k => text.includes(k));
      const fitted = text.includes('fitted');
      const wideLeg = ['wide', 'wide-leg', 'wide leg', 'flared legs', 'palazzo'].some(k => text.includes(k));
      const straightLeg = ['straight', 'straight-cut', 'straight legs', 'straight leg'].some(k => text.includes(k));
      const skinny = ['skinny', 'slim-fit', 'narrow'].some(k => text.includes(k));
      const highWaist = ['high waist', 'high-waist', 'high-waisted', 'hw'].some(k => text.includes(k));
      const oversized = ['oversized', 'oversize', 'loose', 'wide-cut', 'relaxed', 'boxy', 'straight-cut'].some(k => text.includes(k));
      const frills = ['frill', 'ruffle', 'flounce', 'frilled'].some(k => text.includes(k));

      const res = {};

      // 1. Apple
      if (vNeck || wrap) {
        res["apple"] = {
          label: 2,
          reason: aLine ? "Thiết kế vạt chéo cổ chữ V kết hợp tùng xòe A-line kéo dài thân trên, phân tán ánh nhìn khỏi vùng eo và tôn chân thon."
                        : "Cổ chữ V thanh thoát giúp thu gọn thị giác phần thân trên đầy đặn, tạo cảm giác thân hình cao ráo hơn."
        };
      } else if (isBottom && (wideLeg || straightLeg)) {
        res["apple"] = { label: 2, reason: "Quần ống suông/rộng giúp cân bằng tỷ lệ giữa thân trên đầy và thân dưới thon thả." };
      } else if (pencil || (isDress && fitted && !aLine)) {
        res["apple"] = { label: 0, reason: "Phom ôm sát (bodycon/pencil) dễ gây tức mắt và làm lộ khuyết điểm vòng 2 không có độ thắt." };
      } else if (turtleneck || (isTop && text.includes('cropped'))) {
        res["apple"] = { label: 0, reason: "Cổ lọ cao hoặc dáng áo ngắn croptop làm thân trên trông ngắn và dồn sự chú ý vào vòng bụng." };
      } else if (peplum || (puffSleeves && isTop)) {
        res["apple"] = { label: 0, reason: "Chi tiết bèo nhún quanh eo hoặc tay bồng to dễ làm tăng bề dày cho thân trên." };
      } else if (oversized) {
        res["apple"] = { label: 1, reason: "Phom suông rộng giấu dáng tốt ở vòng 2, nhưng cần chất vải rủ nhẹ để tránh trông đồ sộ." };
      } else {
        res["apple"] = { label: 1, reason: "Trang phục kiểu dáng cơ bản, mức độ phù hợp trung bình; có thể phối phụ kiện định hình phom." };
      }

      // 2. Pear
      if (puffSleeves || boatNeck || text.includes('square neck')) {
        res["pear"] = { label: 2, reason: "Chi tiết tay bồng, cổ thuyền hoặc cổ vuông mở rộng thị giác bờ vai, cân bằng hoàn hảo với hông nở." };
      } else if (aLine || (isBottom && (wideLeg || straightLeg))) {
        res["pear"] = { label: 2, reason: "Dáng xòe chữ A hoặc quần ống suông rủ lướt nhẹ qua hông và đùi, che khuyết điểm thân dưới nặng nề cực tốt." };
      } else if ((belted || fittedWaist || highWaist) && !skinny) {
        res["pear"] = { label: 2, reason: "Thiết kế cạp cao hoặc chiết eo làm nổi bật ưu điểm đắt giá nhất của dáng quả lê là vòng eo thon gọn." };
      } else if (skinny || (isBottom && pencil)) {
        res["pear"] = { label: 0, reason: "Quần bó sát hoặc chân váy ôm chặt hông làm lộ rõ sự chênh lệch kích thước hông đùi so với thân trên." };
      } else if (oversized && !belted && (isDress || isOuterwear)) {
        res["pear"] = { label: 0, reason: "Phom suông thẳng thùng thình che mất vòng eo thon và làm nửa dưới trông bè ngang." };
      } else {
        res["pear"] = { label: 1, reason: "Kiểu dáng tiêu chuẩn, không gây bất lợi cho hông đùi; nên sơ vin hoặc phối áo nhấn vai để tôn dáng hơn." };
      }

      // 3. Hourglass
      if ((wrap || belted || fittedWaist || pencil || (fitted && isDress)) && !oversized) {
        res["hourglass"] = { label: 2, reason: "Đường cắt chiết eo, vạt chéo hoặc thắt đai tôn vinh triệt để tỷ lệ vàng eo thắt sâu và đường cong tự nhiên." };
      } else if (vNeck && (isDress || isTop)) {
        res["hourglass"] = { label: 2, reason: "Cổ chữ V kết hợp độ ôm vừa vặn làm nổi bật vòng 1 đầy đặn mà vẫn thanh thoát, quyến rũ." };
      } else if (oversized) {
        res["hourglass"] = { label: 0, reason: "Trang phục suông rộng hoặc phom hộp giấu tiệt đường cong chữ S, làm vóc dáng trở nên nặng nề." };
      } else if (turtleneck && !fittedWaist) {
        res["hourglass"] = { label: 0, reason: "Cổ cao kín kết hợp dáng áo không chiết eo làm ngực trông bị chảy và mất tỷ lệ eo thon." };
      } else {
        res["hourglass"] = { label: 1, reason: "Thiết kế cơ bản; dáng đồng hồ cát mặc khá ổn nhưng sẽ đẹp hơn nếu sơ vin hoặc thêm thắt lưng nhấn eo." };
      }

      // 4. Rectangle
      if (peplum) {
        res["rectangle"] = { label: 2, reason: "Thiết kế peplum chiết eo xòe hông tạo ảo giác hoàn hảo về đường cong eo và vòng 3 nở nang." };
      } else if ((belted || pleated || frills) && (isDress || isTop || isOuterwear)) {
        res["rectangle"] = { label: 2, reason: "Chi tiết thắt đai eo kết hợp xếp ly hoặc bèo nhún tạo thêm độ bồng bềnh và đường cong cho cơ thể thước kẻ." };
      } else if (aLine && (isDress || isBottom)) {
        res["rectangle"] = { label: 2, reason: "Chân váy chữ A xòe giúp phân tách thân trên và thân dưới, định hình vòng eo mềm mại." };
      } else if (oversized && (isDress || isJumpsuit) && !belted) {
        res["rectangle"] = { label: 0, reason: "Trang phục suông thẳng đuột từ trên xuống dưới làm người mặc trông phẳng lì, thiếu điểm nhấn nữ tính." };
      } else if (pencil && !belted) {
        res["rectangle"] = { label: 1, reason: "Chân váy hoặc đầm ôm thẳng nhấn mạnh vào đường nét suông thẳng, ít tạo thêm đường cong nhưng thanh lịch." };
      } else {
        res["rectangle"] = { label: 1, reason: "Mẫu thiết kế cơ bản; có thể phối layer hoặc tạo điểm nhấn thắt lưng để thân hình thêm cuốn hút." };
      }

      // 5. Inverted Triangle
      if (vNeck || wrap) {
        if (puffSleeves) {
          res["inverted_triangle"] = { label: 0, reason: "Dù có cổ V nhưng chi tiết tay bồng to ngang vai càng khiến bờ vai vốn đã rộng thêm phần đồ sộ." };
        } else if (aLine || pleated) {
          res["inverted_triangle"] = { label: 2, reason: "Cổ V thu hẹp thị giác bờ vai, đồng thời chân váy chữ A xếp ly tăng thể tích cho hông, cân bằng hoàn hảo." };
        } else {
          res["inverted_triangle"] = { label: 2, reason: "Cổ chữ V sâu hướng ánh nhìn theo trục dọc, làm mềm đường nét bờ vai ngang và ngực nở." };
        }
      } else if (isBottom && (wideLeg || pleated || aLine)) {
        res["inverted_triangle"] = { label: 2, reason: "Quần ống rộng hoặc chân váy xòe bồng tăng độ nở cho thân dưới, tạo sự đối xứng chuẩn xác với bờ vai." };
      } else if (puffSleeves || boatNeck || (turtleneck && isTop)) {
        res["inverted_triangle"] = { label: 0, reason: "Tay bồng, cổ thuyền kẻ ngang hoặc cổ lọ cao làm bờ vai trông rộng và thô hơn so với tỷ lệ hông." };
      } else if (skinny && isBottom) {
        res["inverted_triangle"] = { label: 0, reason: "Quần ôm sát làm đôi chân trông quá nhỏ bé, làm nổi bật sự mất cân đối với phần vai rộng bên trên." };
      } else if (peplum) {
        res["inverted_triangle"] = { label: 2, reason: "Phần tùng xòe của peplum tạo độ phồng hông, giúp thân hình tam giác ngược cân đối hài hòa." };
      } else {
        res["inverted_triangle"] = { label: 1, reason: "Phom dáng tiêu chuẩn; nên ưu tiên phối cùng quần hoặc chân váy xòe sáng màu để tôn dáng nhất." };
      }

      return res;
    }
module.exports = evaluateStylingInBrowser;
