const pptxgen = require("pptxgenjs");

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.author = "广元市职业高级中学校";
pres.title = "三维赋能广元文旅产业";
pres.subject = "关于中职学校助力广元市文旅产业发展的汇报材料";

// ===== COLOR PALETTE =====
const C = {
  primary: "7A1A1A",
  primaryDark: "5A1010",
  gold: "C4933C",
  goldLight: "D4A843",
  forest: "3D6B4F",
  forestLight: "5A8B6A",
  cream: "F8F4EC",
  creamDark: "EDE5D5",
  dark: "1A1A2E",
  text: "2D2D2D",
  textLight: "6B6B7B",
  white: "FFFFFF",
  slate: "475569",
  bgGray: "F0EBE0",
};

const makeShadow = () => ({ type: "outer", blur: 4, offset: 2, angle: 135, color: "000000", opacity: 0.12 });

// ===== SLIDE 1: Cover =====
function createCoverSlide() {
  const slide = pres.addSlide();
  slide.background = { color: C.primaryDark };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 7.5, y: -0.5, w: 3.5, h: 3,
    fill: { color: "8B2A2A", transparency: 40 }, rotate: 15,
  });
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 8.0, y: 3.0, w: 2.5, h: 3.5,
    fill: { color: C.forest, transparency: 50 }, rotate: -10,
  });

  slide.addText("广元市职业高级中学校", {
    x: 0.8, y: 1.0, w: 8.4, h: 0.5,
    fontSize: 14, color: C.goldLight, fontFace: "Calibri",
    charSpacing: 4, align: "center",
    border: [{ type: "solid", color: C.gold, pt: 0.5 }],
    borderRadius: 12, margin: 0, valign: "middle",
  });

  slide.addText("四好育才 \u00B7 四品铸课 \u00B7 四强基地", {
    x: 0.5, y: 1.8, w: 9, h: 0.7,
    fontSize: 22, color: C.gold, fontFace: "Georgia",
    align: "center", charSpacing: 3,
  });

  slide.addText("\u300C三维赋能\u300D\n广元文旅产业", {
    x: 0.5, y: 2.5, w: 9, h: 1.8,
    fontSize: 44, color: C.white, fontFace: "Georgia",
    bold: true, align: "center", valign: "middle",
    lineSpacingMultiple: 1.2,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 4.2, y: 4.4, w: 1.6, h: 0.02, fill: { color: C.gold },
  });

  slide.addText("汇报材料 \u00B7 2026", {
    x: 0.5, y: 4.6, w: 9, h: 0.4,
    fontSize: 14, color: C.white, fontFace: "Calibri",
    align: "center", transparency: 40,
  });
}

// ===== SLIDE 2: TOC =====
function createTocSlide() {
  const slide = pres.addSlide();
  slide.background = { color: C.cream };

  slide.addText("汇 报 提 纲", {
    x: 0.5, y: 0.5, w: 9, h: 0.8,
    fontSize: 32, color: C.dark, fontFace: "Georgia", bold: true,
    align: "center", margin: 0,
  });

  const items = [
    { num: "1", title: "锻造\u300C品牌专业\u300D集群", desc: "\u57F9\u80B2\u201C\u56DB\u597D\u201D\u6587\u65C5\u4EBA\u624D", sub: "\u4EA7\u6559\u878D\u5408 \u00B7 \u4E13\u4E1A\u7FA4\u5EFA\u8BBE" },
    { num: "2", title: "打造\u300C品牌课程\u300D矩阵", desc: "\u5F00\u53D1\u201C\u56DB\u54C1\u201D\u6587\u65C5\u4EA7\u54C1", sub: "\u8BFE\u7A0B\u4F53\u7CFB \u00B7 \u7279\u8272\u7814\u5B66" },
    { num: "3", title: "升级\u300C品牌基地\u300D生态", desc: "\u5EFA\u8BBE\u201C\u56DB\u5F3A\u201D\u6587\u65C5\u57FA\u5730", sub: "\u5B9E\u8BAD\u57FA\u5730 \u00B7 \u6570\u5B57\u521B\u65B0" },
  ];

  items.forEach((item, i) => {
    const yBase = 1.8 + i * 1.3;

    slide.addShape(pres.shapes.OVAL, {
      x: 1.5, y: yBase + 0.05, w: 0.55, h: 0.55,
      fill: { color: C.primary },
    });
    slide.addText(item.num, {
      x: 1.5, y: yBase + 0.05, w: 0.55, h: 0.55,
      fontSize: 18, color: C.white, fontFace: "Calibri", bold: true,
      align: "center", valign: "middle", margin: 0,
    });

    slide.addText(item.title, {
      x: 2.3, y: yBase, w: 4, h: 0.4,
      fontSize: 20, color: C.dark, fontFace: "Georgia", bold: true, margin: 0,
    });
    slide.addText(item.desc, {
      x: 2.3, y: yBase + 0.4, w: 4, h: 0.3,
      fontSize: 13, color: C.slate, fontFace: "Calibri", margin: 0,
    });

    slide.addText(item.sub, {
      x: 6.5, y: yBase + 0.1, w: 2.5, h: 0.4,
      fontSize: 12, color: C.textLight, fontFace: "Calibri",
      align: "right", margin: 0,
    });

    if (i < 2) {
      slide.addShape(pres.shapes.RECTANGLE, {
        x: 1.5, y: yBase + 0.85, w: 7.5, h: 0.01,
        fill: { color: C.creamDark },
      });
    }
  });
}

// ===== Section Divider Helper =====
function createSectionSlide(number, icon, title, desc, bgColor) {
  const slide = pres.addSlide();
  slide.background = { color: bgColor || C.forest };

  slide.addText(number, {
    x: 7.0, y: 0.2, w: 2.5, h: 1.5,
    fontSize: 80, color: C.white, fontFace: "Georgia", bold: true,
    align: "right", transparency: 80, margin: 0,
  });

  slide.addText(icon, {
    x: 0.5, y: 1.2, w: 1, h: 1,
    fontSize: 48, align: "center", valign: "middle", margin: 0,
  });

  slide.addText(title, {
    x: 0.5, y: 2.2, w: 8.5, h: 1.2,
    fontSize: 36, color: C.white, fontFace: "Georgia", bold: true,
    margin: 0, lineSpacingMultiple: 1.3,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.5, y: 3.5, w: 1.5, h: 0.03,
    fill: { color: C.gold },
  });

  slide.addText(desc, {
    x: 0.5, y: 3.8, w: 8, h: 0.8,
    fontSize: 16, color: C.white, fontFace: "Calibri",
    transparency: 20, margin: 0, lineSpacingMultiple: 1.5,
  });
}

// ===== Content Slide Helper =====
function createContentSlide(tag, title, subtitle, points, imgUrl, credit) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 5.2, h: 5.625, fill: { color: C.cream },
  });
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 5.2, y: 0, w: 4.8, h: 5.625, fill: { color: C.dark },
  });

  // Landscape images (1.68:1) in a portrait area (0.85:1):
  // Fit by width to show full image without distortion, center vertically with contain
  // area: 4.8\" x 5.625\"
  // calc: imgRatio=1260/750=1.68, so w=4.8, h=4.8/1.68=2.857, centered at y=(5.625-2.857)/2=1.384
  slide.addImage({
    path: imgUrl, x: 5.2, y: 1.384, w: 4.8, h: 2.857,
    sizing: { type: "contain", w: 4.8, h: 2.857 },
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 5.2, y: 4.0, w: 4.8, h: 1.625,
    fill: { color: "000000", transparency: 40 },
  });
  slide.addText(credit || "", {
    x: 5.4, y: 4.9, w: 4.4, h: 0.4,
    fontSize: 10, color: C.white, fontFace: "Calibri",
    transparency: 40, margin: 0,
  });

  slide.addText(tag, {
    x: 0.8, y: 0.7, w: 3.5, h: 0.35,
    fontSize: 11, color: C.gold, fontFace: "Calibri",
    bold: true, charSpacing: 2, margin: 0,
  });

  slide.addText(title, {
    x: 0.8, y: 1.05, w: 4.0, h: 1.0,
    fontSize: 26, color: C.primary, fontFace: "Georgia",
    bold: true, margin: 0, lineSpacingMultiple: 1.2,
  });

  slide.addText(subtitle, {
    x: 0.8, y: 2.05, w: 4.0, h: 0.35,
    fontSize: 13, color: C.textLight, fontFace: "Calibri", margin: 0,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.8, y: 2.5, w: 3.5, h: 0.015,
    fill: { color: C.creamDark },
  });

  if (points && points.length > 0) {
    const bulletItems = points.map((p, i) => ({
      text: p,
      options: {
        bullet: { type: "bullet", color: C.gold },
        breakLine: i < points.length - 1,
        fontSize: 13, color: C.text, fontFace: "Calibri",
        paraSpaceAfter: 6,
      },
    }));
    slide.addText(bulletItems, {
      x: 0.8, y: 2.7, w: 4.0, h: 2.5,
      valign: "top", margin: 0,
    });
  }
}

// ===== 2x2 Grid Slide Helper =====
function createGridSlide(tag, title, items) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 1.4, fill: { color: C.cream },
  });
  slide.addText(tag, {
    x: 0.8, y: 0.3, w: 8, h: 0.35,
    fontSize: 11, color: C.gold, fontFace: "Calibri",
    bold: true, charSpacing: 2, margin: 0,
  });
  slide.addText(title, {
    x: 0.8, y: 0.65, w: 8, h: 0.55,
    fontSize: 26, color: C.primary, fontFace: "Georgia",
    bold: true, margin: 0,
  });

  const positions = [
    { x: 0.5, y: 1.6 }, { x: 5.0, y: 1.6 },
    { x: 0.5, y: 3.6 }, { x: 5.0, y: 3.6 },
  ];

  items.forEach((item, i) => {
    const pos = positions[i] || { x: 0.5, y: 1.6 + i * 2.0 };

    slide.addShape(pres.shapes.RECTANGLE, {
      x: pos.x, y: pos.y, w: 4.3, h: 1.8,
      fill: { color: C.cream }, shadow: makeShadow(),
    });
    slide.addShape(pres.shapes.RECTANGLE, {
      x: pos.x, y: pos.y, w: 0.06, h: 1.8,
      fill: { color: item.accent || C.primary },
    });

    slide.addText(item.icon || "\u2666", {
      x: pos.x + 0.25, y: pos.y + 0.2, w: 0.4, h: 0.4,
      fontSize: 22, align: "center", valign: "middle", margin: 0,
    });

    slide.addText(item.title, {
      x: pos.x + 0.75, y: pos.y + 0.2, w: 3.3, h: 0.4,
      fontSize: 17, color: item.accent || C.forest, fontFace: "Georgia",
      bold: true, margin: 0,
    });

    slide.addText(item.desc, {
      x: pos.x + 0.75, y: pos.y + 0.65, w: 3.3, h: 1.0,
      fontSize: 12, color: C.slate, fontFace: "Calibri",
      margin: 0, lineSpacingMultiple: 1.4,
    });
  });
}

// ===== Timeline Slide =====
function createTimelineSlide(title, events) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 1.4, fill: { color: C.bg },
  });
  slide.addText(title, {
    x: 0.8, y: 0.35, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  const lineY = 3.4;
  slide.addShape(pres.shapes.LINE, {
    x: 0.8, y: lineY, w: 8.4, h: 0, line: { color: C.accent, width: 1.5 },
  });

  events.forEach((evt, i) => {
    const xPos = 1.0 + (i / (events.length - 1)) * 8.0;
    slide.addShape(pres.shapes.OVAL, {
      x: xPos - 0.15, y: lineY - 0.15, w: 0.3, h: 0.3,
      fill: { color: C.primary },
    });
    slide.addText(evt.year || evt.label, {
      x: xPos - 1.0, y: lineY - 0.9, w: 2.0, h: 0.5,
      fontSize: 16, color: C.primary, fontFace: "Georgia", bold: true,
      align: "center", margin: 0,
    });
    slide.addText(evt.desc || "", {
      x: xPos - 1.2, y: lineY + 0.4, w: 2.4, h: 1.0,
      fontSize: 11, color: C.slate, fontFace: "Calibri",
      align: "center", margin: 0, lineSpacingMultiple: 1.3,
    });
  });
}

// ===== Comparison Slide =====
function createComparisonSlide(title, left, right) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addText(title, {
    x: 0.8, y: 0.3, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.5, y: 1.2, w: 4.3, h: 4.0, fill: { color: C.bg },
    shadow: makeShadow(),
  });
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.5, y: 1.2, w: 4.3, h: 0.06, fill: { color: C.primary },
  });
  slide.addText(left.label, {
    x: 0.8, y: 1.5, w: 3.7, h: 0.5,
    fontSize: 18, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });
  const leftItems = left.points.map((p, i) => ({
    text: p, options: {
      bullet: { type: "bullet", color: C.accent }, breakLine: i < left.points.length - 1,
      fontSize: 13, color: C.text, fontFace: "Calibri", paraSpaceAfter: 5,
    },
  }));
  slide.addText(leftItems, { x: 0.8, y: 2.2, w: 3.7, h: 2.5, valign: "top", margin: 0 });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 4.95, y: 1.5, w: 0.04, h: 3.0, fill: { color: C.accent },
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 5.2, y: 1.2, w: 4.3, h: 4.0, fill: { color: C.bg },
    shadow: makeShadow(),
  });
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 5.2, y: 1.2, w: 4.3, h: 0.06, fill: { color: C.secondary },
  });
  slide.addText(right.label, {
    x: 5.5, y: 1.5, w: 3.7, h: 0.5,
    fontSize: 18, color: C.secondary, fontFace: "Georgia", bold: true, margin: 0,
  });
  const rightItems = right.points.map((p, i) => ({
    text: p, options: {
      bullet: { type: "bullet", color: C.secondaryLight }, breakLine: i < right.points.length - 1,
      fontSize: 13, color: C.text, fontFace: "Calibri", paraSpaceAfter: 5,
    },
  }));
  slide.addText(rightItems, { x: 5.5, y: 2.2, w: 3.7, h: 2.5, valign: "top", margin: 0 });
}

// ===== Big Number Slide =====
function createBigNumberSlide(title, numbers) {
  const slide = pres.addSlide();
  slide.background = { color: C.bg };

  slide.addText(title, {
    x: 0.8, y: 0.4, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, align: "center", margin: 0,
  });

  const count = numbers.length;
  const colW = Math.min(8.4 / count, 4.0);
  const startX = (10 - colW * count) / 2;

  numbers.forEach((n, i) => {
    const xPos = startX + i * colW;
    slide.addText(n.value, {
      x: xPos, y: 1.8, w: colW, h: 1.4,
      fontSize: n.fontSize || 52, color: C.primary, fontFace: "Georgia",
      bold: true, align: "center", valign: "middle", margin: 0,
    });
    slide.addText(n.label, {
      x: xPos + 0.2, y: 3.2, w: colW - 0.4, h: 0.4,
      fontSize: 14, color: C.slate, fontFace: "Calibri",
      align: "center", margin: 0,
    });
    if (n.sub) {
      slide.addText(n.sub, {
        x: xPos + 0.2, y: 3.6, w: colW - 0.4, h: 0.4,
        fontSize: 11, color: C.textLight, fontFace: "Calibri",
        align: "center", margin: 0,
      });
    }
  });
}

// ===== Full Image Background Slide =====
function createFullImageBackgroundSlide(title, subtitle, imgUrl, credit) {
  const slide = pres.addSlide();
  slide.background = { color: C.dark };

  slide.addImage({
    path: imgUrl, x: 0, y: 0, w: 10, h: 5.625,
    sizing: { type: "contain", w: 10, h: 5.625 },
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 5.625,
    fill: { color: "000000", transparency: 45 },
  });

  slide.addText(title, {
    x: 0.8, y: 1.5, w: 8.4, h: 1.4,
    fontSize: 38, color: C.white, fontFace: "Georgia", bold: true,
    align: "center", valign: "middle", margin: 0,
  });

  if (subtitle) {
    slide.addShape(pres.shapes.RECTANGLE, {
      x: 4.0, y: 3.1, w: 2.0, h: 0.02, fill: { color: C.accent },
    });
    slide.addText(subtitle, {
      x: 1.0, y: 3.3, w: 8.0, h: 0.8,
      fontSize: 16, color: C.white, fontFace: "Calibri",
      align: "center", transparency: 30, margin: 0,
    });
  }

  if (credit) {
    slide.addText(credit, {
      x: 0.5, y: 5.0, w: 9.0, h: 0.3,
      fontSize: 10, color: C.white, fontFace: "Calibri",
      align: "right", transparency: 40, margin: 0,
    });
  }
}

// ===== Flow Steps Slide =====
function createFlowStepsSlide(title, steps) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 1.4, fill: { color: C.bg },
  });
  slide.addText(title, {
    x: 0.8, y: 0.35, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  const stepW = Math.min((8.4 - 0.3 * (steps.length - 1)) / steps.length, 2.2);
  const totalW = stepW * steps.length + 0.3 * (steps.length - 1);
  const startX = (10 - totalW) / 2;

  steps.forEach((step, i) => {
    const xPos = startX + i * (stepW + 0.3);

    slide.addShape(pres.shapes.OVAL, {
      x: xPos + stepW / 2 - 0.25, y: 2.0, w: 0.5, h: 0.5,
      fill: { color: C.primary },
    });
    slide.addText(String(i + 1), {
      x: xPos + stepW / 2 - 0.25, y: 2.0, w: 0.5, h: 0.5,
      fontSize: 18, color: C.white, fontFace: "Calibri", bold: true,
      align: "center", valign: "middle", margin: 0,
    });

    slide.addText(step.title, {
      x: xPos, y: 2.7, w: stepW, h: 0.4,
      fontSize: 15, color: C.primary, fontFace: "Georgia", bold: true,
      align: "center", margin: 0,
    });
    slide.addText(step.desc || "", {
      x: xPos + 0.1, y: 3.2, w: stepW - 0.2, h: 1.0,
      fontSize: 11, color: C.slate, fontFace: "Calibri",
      align: "center", margin: 0, lineSpacingMultiple: 1.3,
    });

    if (i < steps.length - 1) {
      slide.addShape(pres.shapes.LINE, {
        x: xPos + stepW + 0.02, y: 2.25, w: 0.26, h: 0,
        line: { color: C.accent, width: 1, dashType: "dash" },
      });
    }
  });
}

// ===== Two Column Text Slide =====
function createTwoColumnTextSlide(title, leftCol, rightCol) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addText(title, {
    x: 0.8, y: 0.3, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.8, y: 1.1, w: 8.4, h: 0.015, fill: { color: C.bgDark },
  });

  const colW = 3.9;
  slide.addText(leftCol.title, {
    x: 0.8, y: 1.4, w: colW, h: 0.4,
    fontSize: 16, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });
  slide.addText(leftCol.body, {
    x: 0.8, y: 1.9, w: colW, h: 3.2,
    fontSize: 12, color: C.text, fontFace: "Calibri",
    margin: 0, lineSpacingMultiple: 1.5, valign: "top",
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 4.95, y: 1.4, w: 0.015, h: 3.5, fill: { color: C.bgDark },
  });

  slide.addText(rightCol.title, {
    x: 5.2, y: 1.4, w: colW, h: 0.4,
    fontSize: 16, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });
  slide.addText(rightCol.body, {
    x: 5.2, y: 1.9, w: colW, h: 3.2,
    fontSize: 12, color: C.text, fontFace: "Calibri",
    margin: 0, lineSpacingMultiple: 1.5, valign: "top",
  });
}

// ===== Three Cards Slide =====
function createThreeCardsSlide(title, cards) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 1.4, fill: { color: C.bg },
  });
  slide.addText(title, {
    x: 0.8, y: 0.35, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  const cardW = 2.8;
  const gap = 0.3;
  const totalW = cardW * 3 + gap * 2;
  const startX = (10 - totalW) / 2;

  cards.forEach((card, i) => {
    const xPos = startX + i * (cardW + gap);

    slide.addShape(pres.shapes.RECTANGLE, {
      x: xPos, y: 1.8, w: cardW, h: 3.3,
      fill: { color: C.bg }, shadow: makeShadow(),
    });
    slide.addShape(pres.shapes.RECTANGLE, {
      x: xPos, y: 1.8, w: cardW, h: 0.06,
      fill: { color: card.accent || C.primary },
    });

    slide.addText(card.icon || "\u2666", {
      x: xPos + 0.2, y: 2.1, w: 0.5, h: 0.5,
      fontSize: 28, align: "center", valign: "middle", margin: 0,
    });
    slide.addText(card.title, {
      x: xPos + 0.8, y: 2.15, w: cardW - 1.0, h: 0.45,
      fontSize: 16, color: card.accent || C.primary, fontFace: "Georgia",
      bold: true, margin: 0, valign: "middle",
    });
    slide.addText(card.desc || "", {
      x: xPos + 0.2, y: 2.8, w: cardW - 0.4, h: 2.0,
      fontSize: 11, color: C.slate, fontFace: "Calibri",
      margin: 0, lineSpacingMultiple: 1.4, valign: "top",
    });
  });
}

// ===== Quote Slide =====
function createQuoteSlide(quote, source) {
  const slide = pres.addSlide();
  slide.background = { color: C.bg };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 1.5, y: 1.0, w: 0.08, h: 2.8, fill: { color: C.accent },
  });

  slide.addText(`\u201C${quote}\u201D`, {
    x: 2.0, y: 1.2, w: 7.0, h: 2.2,
    fontSize: 20, color: C.text, fontFace: "Georgia", italic: true,
    margin: 0, lineSpacingMultiple: 1.5, valign: "middle",
  });

  if (source) {
    slide.addText(`\u2014\u2014 ${source}`, {
      x: 2.0, y: 3.6, w: 7.0, h: 0.4,
      fontSize: 11, color: C.textLight, fontFace: "Calibri",
      align: "right", margin: 0,
    });
  }
}

// ===== Table Slide =====
function createTableSlide(title, headers, rows) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 1.4, fill: { color: C.bg },
  });
  slide.addText(title, {
    x: 0.8, y: 0.35, w: 8.4, h: 0.7,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true, margin: 0,
  });

  const colW = 8.4 / headers.length;
  const rowH = 0.4;

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.8, y: 1.8, w: 8.4, h: rowH, fill: { color: C.primary },
  });
  headers.forEach((h, i) => {
    slide.addText(h, {
      x: 0.8 + i * colW, y: 1.8, w: colW, h: rowH,
      fontSize: 13, color: C.white, fontFace: "Calibri", bold: true,
      align: "center", valign: "middle", margin: 0,
    });
  });

  rows.forEach((row, ri) => {
    const bgColor = ri % 2 === 0 ? C.white : C.bg;
    slide.addShape(pres.shapes.RECTANGLE, {
      x: 0.8, y: 2.2 + ri * rowH, w: 8.4, h: rowH,
      fill: { color: bgColor },
      line: { color: C.bgDark, width: 0.3 },
    });
    row.forEach((cell, ci) => {
      slide.addText(String(cell), {
        x: 0.8 + ci * colW, y: 2.2 + ri * rowH, w: colW, h: rowH,
        fontSize: 11, color: C.text, fontFace: "Calibri",
        align: "center", valign: "middle", margin: 0,
      });
    });
  });
}

// ===== Mixed Content Slide =====
function createMixedContentSlide(tag, title, subtitle, points, imgUrl, credit) {
  const slide = pres.addSlide();
  slide.background = { color: C.white };

  slide.addText(tag, {
    x: 0.8, y: 0.5, w: 5.0, h: 0.3,
    fontSize: 11, color: C.accent, fontFace: "Calibri",
    bold: true, charSpacing: 2, margin: 0,
  });

  slide.addText(title, {
    x: 0.8, y: 0.85, w: 5.0, h: 0.9,
    fontSize: 26, color: C.primary, fontFace: "Georgia", bold: true,
    margin: 0, lineSpacingMultiple: 1.2,
  });

  slide.addText(subtitle, {
    x: 0.8, y: 1.8, w: 5.0, h: 0.35,
    fontSize: 13, color: C.textLight, fontFace: "Calibri", margin: 0,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.8, y: 2.25, w: 4.0, h: 0.015, fill: { color: C.bgDark },
  });

  if (points && points.length > 0) {
    const items = points.map((p, i) => ({
      text: p, options: {
        bullet: { type: "bullet", color: C.accent },
        breakLine: i < points.length - 1,
        fontSize: 13, color: C.text, fontFace: "Calibri", paraSpaceAfter: 6,
      },
    }));
    slide.addText(items, { x: 0.8, y: 2.4, w: 5.0, h: 2.8, valign: "top", margin: 0 });
  }

  const imgH = 3.5;
  const imgY = (5.625 - imgH) / 2;
  slide.addImage({
    path: imgUrl, x: 5.8, y: imgY, w: 3.7, h: imgH,
    sizing: { type: "contain", w: 3.7, h: imgH },
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 5.8, y: imgY + imgH - 0.6, w: 3.7, h: 0.6,
    fill: { color: "000000", transparency: 40 },
  });
  slide.addText(credit || "", {
    x: 5.9, y: imgY + imgH - 0.5, w: 3.5, h: 0.4,
    fontSize: 9, color: C.white, fontFace: "Calibri",
    transparency: 40, margin: 0,
  });
}
function createSummarySlide() {
  const slide = pres.addSlide();
  slide.background = { color: C.primaryDark };

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 6.5, y: 3.5, w: 4.5, h: 3,
    fill: { color: C.forest, transparency: 50 }, rotate: -15,
  });

  slide.addText("\u4E09\u7EF4\u8D4B\u80FD \u00B7 \u6587\u65C5\u65B0\u7BC7", {
    x: 0.8, y: 0.6, w: 8.4, h: 0.9,
    fontSize: 36, color: C.white, fontFace: "Georgia",
    bold: true, align: "center", margin: 0,
  });

  slide.addShape(pres.shapes.RECTANGLE, {
    x: 3.8, y: 1.6, w: 2.4, h: 0.02, fill: { color: C.gold },
  });

  const items = [
    { num: "\u56DB\u597D", label: "\u597D\u5473 \u00B7 \u597D\u5C45 \u00B7 \u597D\u5BA2 \u00B7 \u597D\u793C", sub: "\u54C1\u724C\u4E13\u4E1A\u96C6\u7FA4" },
    { num: "\u56DB\u54C1", label: "\u8700\u9053 \u00B7 \u5973\u7687 \u00B7 \u7EA2\u8272 \u00B7 \u5EB7\u517B", sub: "\u54C1\u724C\u8BFE\u7A0B\u77E9\u9635" },
    { num: "\u56DB\u5F3A", label: "\u5171\u751F \u00B7 \u5E97\u94FA \u00B7 \u6570\u5B57 \u00B7 \u5171\u4EAB", sub: "\u54C1\u724C\u57FA\u5730\u751F\u6001" },
  ];

  items.forEach((item, i) => {
    const xPos = 1.0 + i * 3.0;

    slide.addShape(pres.shapes.RECTANGLE, {
      x: xPos, y: 2.2, w: 2.4, h: 2.4,
      fill: { color: C.primary, transparency: 30 },
      line: { color: C.gold, width: 0.5, transparency: 40 },
    });

    slide.addText(item.num, {
      x: xPos, y: 2.4, w: 2.4, h: 0.8,
      fontSize: 42, color: C.goldLight, fontFace: "Georgia",
      bold: true, align: "center", valign: "middle", margin: 0,
    });

    slide.addText(item.label, {
      x: xPos + 0.15, y: 3.2, w: 2.1, h: 0.6,
      fontSize: 13, color: C.white, fontFace: "Calibri",
      align: "center", margin: 0, lineSpacingMultiple: 1.3,
    });

    slide.addText(item.sub, {
      x: xPos + 0.15, y: 3.7, w: 2.1, h: 0.4,
      fontSize: 11, color: C.white, fontFace: "Calibri",
      align: "center", transparency: 40, margin: 0,
    });
  });

  slide.addText("\u5E7F\u5143\u5E02\u804C\u4E1A\u9AD8\u7EA7\u4E2D\u5B66\u6821 \u00B7 \u52A9\u529B\u5E7F\u5143\u6587\u65C5\u4EA7\u4E1A\u5168\u57DF\u5168\u4E1A\u6001\u53D1\u5C55", {
    x: 0.8, y: 4.9, w: 8.4, h: 0.4,
    fontSize: 12, color: C.white, fontFace: "Calibri",
    align: "center", transparency: 50, margin: 0,
  });
}

// ===== BUILD ALL SLIDES =====

createCoverSlide();                                     // 1. Cover
createTocSlide();                                       // 2. TOC

createSectionSlide(
  "01", "\uD83C\uDFDB",
  "\u953B\u9020\u300C\u54C1\u724C\u4E13\u4E1A\u300D\u96C6\u7FA4",
  "\u57F9\u80B2\u201C\u56DB\u597D\u201D\u6587\u65C5\u4EBA\u624D \u00B7 \u6784\u5EFA\u201C\u6C89\u6D78\u5F0F\u6587\u65C5\u201D\u4E13\u4E1A\u7FA4",
  C.forest
);                                                      // 3. Section 1

createContentSlide(
  "\uD83C\uDF5C \u5E7F\u5143\u597D\u5473",
  "\u4E2D\u9910\u70F9\u996A\u4E13\u4E1A\n\u897F\u5F0F\u9910\u996E\u65B9\u5411",
  "\u670D\u52A1\u201C\u5E7F\u5143\u597D\u5473\u201D\u7F8E\u98DF\u54C1\u724C",
  [
    "\u670D\u52A1\u201C\u5E7F\u5143\u597D\u5473\u201D\u7F8E\u98DF\u54C1\u724C\u6253\u9020",
    "\u5F00\u8BBE\u897F\u5F0F\u9910\u996E\u4E13\u4E1A\u65B9\u5411",
    "\u627F\u529E\u7701\u7EA7\u70F9\u996A\u8D5B\u4E8B",
    "\u53C2\u52A0\u4E16\u754C\u6280\u80FD\u5927\u8D5B\u6BD4\u62FC",
    "\u52A9\u529B\u201C\u5DDD\u5317\u7F8E\u98DF\u4E4B\u90FD\u201D\u5EFA\u8BBE",
  ],
  "https://images.pexels.com/photos/33692911/pexels-photo-33692911.png?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by Vincent Tan on Pexels"
);                                                      // 4.

createContentSlide(
  "\uD83C\uDFE1 \u5E7F\u5143\u597D\u5C45",
  "\u65C5\u6E38\u4E13\u4E1A\n\u4F11\u95F2\u519C\u4E1A\u65B9\u5411",
  "\u670D\u52A1\u201C\u5E7F\u5143\u597D\u5C45\u201D\u4F4F\u5BBF\u54C1\u724C",
  [
    "\u5F15\u8FDB\u54C1\u724C\u9152\u5E97\u8FD0\u8425\u4F01\u4E1A",
    "\u5408\u4F5C\u5EFA\u8BBE\u4EA7\u6559\u878D\u5408\u9152\u5E97",
    "\u62D3\u5EFA\u73B0\u4EE3\u670D\u52A1\u4E1A\u4EA7\u6559\u878D\u5408\u5B9E\u8BAD\u4E2D\u5FC3",
    "\u79EF\u6781\u53C2\u4E0E\u56FD\u5BB6\u7EA7\u65C5\u6E38\u6C11\u5BBF\u5EFA\u8BBE",
  ],
  "https://images.pexels.com/photos/7494233/pexels-photo-7494233.jpeg?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by Leon Huang on Pexels"
);                                                      // 5.

createContentSlide(
  "\uD83D\uDE80 \u5E7F\u5143\u597D\u5BA2",
  "\u65C5\u6E38\u4E13\u4E1A\n\u822A\u7A7A\u670D\u52A1\u65B9\u5411",
  "\u670D\u52A1\u201C\u5E7F\u5143\u597D\u5BA2\u201D\u7545\u6E38\u54C1\u724C",
  [
    "\u6DF1\u5316\u6821\u4F01\u5408\u4F5C\uFF0C\u52A0\u5F3A\u65C5\u884C\u793E\u5408\u4F5C\u6DF1\u5EA6",
    "\u63A8\u52A8\u8DE8\u7701\u5E02\u65C5\u884C\u7EBF\u8DEF\u5F00\u53D1\u8BBE\u8BA1",
    "\u5171\u4EAB\u5E02\u5916\u5BA2\u6E90",
    "\u6253\u9020\u5DDD\u6E1D\u5165\u5883\u65C5\u6E38\u9EC4\u91D1\u7EBF",
  ],
  "https://images.pexels.com/photos/35143804/pexels-photo-35143804.jpeg?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by Abderrahmane Habibi on Pexels"
);                                                      // 6.

createContentSlide(
  "\uD83C\uDF81 \u5E7F\u5143\u597D\u793C",
  "\u6570\u5B57\u827A\u672F\u4E13\u4E1A\u7FA4",
  "\u670D\u52A1\u201C\u5E7F\u5143\u597D\u793C\u201D\u8D2D\u7269\u54C1\u724C",
  [
    "AI\u6280\u672F\u5728\u54C1\u724C\u5BA3\u4F20\u4E2D\u5E7F\u6CDB\u5E94\u7528",
    "\u60C5\u666F\u518D\u73B0\u4E0E\u9884\u8BA2\u9884\u7EA6\u6570\u5B57\u5316",
    "\u6587\u521BIP\u5F00\u53D1\u4E0E\u6570\u5B57\u6587\u65C5\u573A\u666F",
    "\u5927\u529B\u63D0\u5347\u65C5\u6E38\u5546\u54C1\u54C1\u8D28",
  ],
  "https://images.pexels.com/photos/35171759/pexels-photo-35171759.jpeg?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by Abderrahmane Habibi on Pexels"
);                                                      // 7.

createSectionSlide(
  "02", "\uD83D\uDCDA",
  "\u6253\u9020\u300C\u54C1\u724C\u8BFE\u7A0B\u300D\u77E9\u9635",
  "\u5F00\u53D1\u201C\u56DB\u54C1\u201D\u6587\u65C5\u4EA7\u54C1 \u00B7 \u6784\u5EFA\u7279\u8272\u8BFE\u7A0B\u4F53\u7CFB",
  C.primary
);                                                      // 8. Section 2

createGridSlide(
  "\uD83D\uDCD6 \u8BFE\u7A0B\u5EFA\u8BBE",
  "\u300C\u56DB\u54C1\u300D\u6587\u65C5\u8BFE\u7A0B\u77E9\u9635",
  [
    {
      icon: "\uD83C\uDFD4",
      title: "\u5251\u95E8\u8700\u9053\u8BFE\u7A0B\u7FA4",
      desc: "\u8700\u9053\u5386\u53F2\u4E0E\u6587\u5316\u3001\u81EA\u7136\u666F\u89C2\u6E38\u89C8\u3001\u5251\u95E8\u8C46\u8150\u5DE5\u827A\u3001\u8700\u9053\u8BD7\u8BCD\u9274\u8D4F\u3001\u4E09\u56FD\u6587\u5316\u5B9E\u666F\u89E3\u8BF4\u3002",
      accent: C.forest,
    },
    {
      icon: "\uD83D\uDC51",
      title: "\u5973\u7687\u6545\u91CC\u7814\u5B66\u8BFE\u7A0B",
      desc: "\u4EE5\u6B66\u5219\u5929\u4F20\u5947\u4EBA\u751F\u4E3A\u80CC\u666F\uFF0C\u56F4\u7ED5\u5510\u671D\u6C11\u4FD7\u3001\u8863\u7740\u670D\u9970\u3001\u996E\u98DF\u751F\u6D3B\u5EFA\u8BBE\u7279\u8272\u7814\u5B66\u8BFE\u7A0B\u3002",
      accent: C.gold,
    },
    {
      icon: "\uD83D\uDD25",
      title: "\u7EA2\u8272\u70ED\u571F\u8BFE\u7A0B\u601D\u653F",
      desc: "\u6316\u6398\u7EA2\u8272\u6587\u5316\u8D44\u6E90\uFF0C\u79EF\u7D2F\u9769\u547D\u5386\u53F2\u3001\u7EA2\u8272\u6545\u4E8B\u3001\u82F1\u96C4\u4E8B\u8FF9\u7B49\u601D\u653F\u8F7D\u4F53\u3002",
      accent: C.primary,
    },
    {
      icon: "\uD83C\uDF3F",
      title: "\u5EB7\u517B\u80DC\u5730\u6587\u5BA3\u6D3B\u52A8",
      desc: "\u7ED3\u5408\u5E7F\u5143\u81EA\u7136\u98CE\u5149\u4E0E\u5EB7\u517B\u8D44\u6E90\uFF0C\u5F00\u5C55\u7EBF\u4E0A\u7EBF\u4E0B\u6587\u5316\u5BA3\u4F20\u6D3B\u52A8\u3002",
      accent: C.forestLight,
    },
  ]
);                                                      // 9.

createContentSlide(
  "\uD83C\uDFD4 \u5251\u95E8\u8700\u9053",
  "\u8700\u9053\u6587\u5316\u8BFE\u7A0B\u7FA4",
  "\u6DF1\u5165\u6316\u6398\u4E09\u56FD\u8700\u9053\u6587\u5316\u4EF7\u503C",
  [
    "\u8700\u9053\u5386\u53F2\u4E0E\u6587\u5316\u8BFE\u7A0B",
    "\u5251\u95E8\u8700\u9053\u81EA\u7136\u666F\u89C2\u6E38\u89C8",
    "\u5251\u95E8\u8C46\u8150\u5DE5\u827A\u4F20\u627F",
    "\u8700\u9053\u8BD7\u8BCD\u9274\u8D4F",
    "\u4E09\u56FD\u6587\u5316\u5B9E\u666F\u89E3\u8BF4",
  ],
  "https://images.pexels.com/photos/28856539/pexels-photo-28856539.jpeg?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by jinjian zhang on Pexels"
);                                                      // 10.

createContentSlide(
  "\uD83D\uDC51 \u5973\u7687\u6545\u91CC",
  "\u7279\u8272\u7814\u5B66\u8BFE\u7A0B",
  "\u6B66\u5219\u5929\u4F20\u5947 \u00B7 \u76DB\u5510\u6587\u5316\u4F53\u9A8C",
  [
    "\u4EE5\u6B66\u5219\u5929\u4F20\u5947\u4EBA\u751F\u4E3A\u80CC\u666F",
    "\u5510\u671D\u6C11\u4FD7\u4E60\u60EF\u4E0E\u8863\u7740\u670D\u9970",
    "\u76DB\u5510\u996E\u98DF\u6587\u5316\u751F\u6D3B",
    "\u5386\u53F2\u6545\u4E8B\u8BB2\u89E3\u4E0E\u9057\u5740\u53C2\u89C2",
    "\u5386\u53F2\u4EBA\u7269\u89D2\u8272\u626E\u6F14\u4E92\u52A8",
  ],
  "https://images.pexels.com/photos/35171760/pexels-photo-35171760.jpeg?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by Abderrahmane Habibi on Pexels"
);                                                      // 11.

createSectionSlide(
  "03", "\uD83D\uDD27",
  "\u5347\u7EA7\u300C\u54C1\u724C\u57FA\u5730\u300D\u751F\u6001",
  "\u5EFA\u8BBE\u201C\u56DB\u5F3A\u201D\u6587\u65C5\u57FA\u5730 \u00B7 \u4EA7\u6559\u878D\u5408\u65B0\u751F\u6001",
  C.forest
);                                                      // 12. Section 3

createGridSlide(
  "\uD83C\uDFD7 \u57FA\u5730\u5EFA\u8BBE",
  "\u300C\u56DB\u5F3A\u300D\u6587\u65C5\u5B9E\u8BAD\u57FA\u5730",
  [
    {
      icon: "\uD83C\uDFD7",
      title: "\u573A\u666F\u5171\u751F\u751F\u4EA7\u5B9E\u8BAD\u57FA\u5730",
      desc: "\u65B0\u5EFA8000\u33A1\u5B9E\u8BAD\u57FA\u5730\uFF0C\u6DB5\u76D6\u667A\u6167\u65C5\u6E38\u5B9E\u8BAD\u5BA4\u3001\u4E2D\u592E\u53A8\u623F\u5DE5\u574A\u3001\u6C49\u670D\u4F53\u9A8C\u9986\u3002",
      accent: C.forest,
    },
    {
      icon: "\uD83C\uDFEA",
      title: "\u6559\u5B66\u5E97\u94FA\u9879\u76EE\u5B9E\u8BAD\u57FA\u5730",
      desc: "\u5F00\u529E\u70D8\u7119\u57F9\u8BAD\u5B66\u9662\uFF0C\u70F9\u996A\u4E13\u4E1A\u521B\u4E1A\u5E97\u9762\uFF0C\u7F8E\u53D1\u4E13\u4E1A\u793E\u533A\u7F8E\u5BB9\u5E97\uFF0C\u670D\u88C5\u4E13\u4E1A\u5A5A\u7EB1\u9986\u3002",
      accent: C.gold,
    },
    {
      icon: "\uD83D\uDCA1",
      title: "\u667A\u6167\u6587\u65C5\u6570\u5B57\u521B\u610F\u57FA\u5730",
      desc: "\u5229\u7528VR/AR\u6280\u672F\uFF0C\u6574\u5408\u5386\u53F2\u6587\u5316\u3001\u81EA\u7136\u666F\u89C2\u3001\u73B0\u4EE3\u827A\u672F\u7B49\u8D44\u6E90\u3002",
      accent: C.primary,
    },
    {
      icon: "\uD83E\uDD1D",
      title: "\u8D44\u6E90\u5171\u4EAB\u884C\u4E1A\u6807\u51C6\u57FA\u5730",
      desc: "\u6C47\u805A\u6587\u65C5\u4F01\u4E1A\u5171\u540C\u5236\u5B9A\u5E7F\u5143\u83DC\u5DE5\u827A\u6807\u51C6\u3001\u7279\u8272\u5C0F\u5403\u6807\u51C6\u3001\u5973\u7687\u670D\u9970\u5986\u5BB9\u89C4\u8303\u7B49\u5730\u6807\u3002",
      accent: C.forestLight,
    },
  ]
);                                                      // 13.

createContentSlide(
  "\uD83D\uDCA1 \u6570\u5B57\u8D4B\u80FD",
  "\u667A\u6167\u6587\u65C5\n\u4E0E\u6807\u51C6\u5171\u5EFA",
  "\u521B\u65B0\u9A71\u52A8 \u00B7 \u6807\u51C6\u5F15\u9886",
  [
    "\u865A\u62DF\u4EFF\u771F\u6559\u5B66\u7CFB\u7EDF\u4E0E\u6A21\u62DF\u5BFC\u6E38\u5B9E\u8BAD",
    "VR/AR\u6280\u672F\u521B\u65B0\u5C55\u793A\u5386\u53F2\u6587\u5316",
    "\u667A\u80FD\u5316\u4E92\u52A8\u5316\u6587\u65C5\u6559\u80B2\u5E73\u53F0",
    "\u5236\u5B9A\u5E7F\u5143\u83DC\u5DE5\u827A\u7B49\u884C\u4E1A\u5730\u65B9\u6807\u51C6",
    "\u7EDF\u4E00\u670D\u52A1\u6807\u51C6\u3001\u6280\u672F\u89C4\u8303\u548C\u7BA1\u7406\u6D41\u7A0B",
  ],
  "https://images.pexels.com/photos/33986511/pexels-photo-33986511.png?auto=compress&cs=tinysrgb&w=1260&h=750&fit=crop",
  "Photo by rf43f on Pexels"
);                                                      // 14.

createSummarySlide();                                   // 15. Summary

// ===== WRITE FILE =====
pres.writeFile({ fileName: "./output.pptx" })
  .then(() => console.log("PPTX created successfully!"))
  .catch((err) => console.error("Error:", err));
