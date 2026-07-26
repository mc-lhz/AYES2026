// template_preview.js
// 输入：FormPilot 模板 JSON（schema 对象）
// 输出：预览表格的 HTML 标签字符串（<table>...</table>），样式内联，零外部 CSS 依赖
// 纯前端 / Node 双用，零依赖。可作为模块 import，也可在浏览器全局直接调用。
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.renderTemplatePreview = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // 内联样式表（嵌入每个标签的 style 属性，使输出自带样式、不依赖外部 CSS）
  var STY = {
    table: 'border-collapse:collapse;width:100%;font-size:14px;font-family:-apple-system,Segoe UI,Roboto,sans-serif;',
    th: 'border:1px solid #ddd;padding:6px 8px;text-align:left;background:#f5f7fa;',
    td: 'border:1px solid #ddd;padding:6px 8px;text-align:left;',
    ctrl: 'width:100%;box-sizing:border-box;',
    badge: 'font-size:11px;padding:1px 5px;border-radius:4px;margin-left:4px;',
    req: 'background:#ffe0e0;color:#c00;',
    opt: 'background:#eef;color:#46c;',
    type: 'background:#eee;color:#666;'
  };

  // HTML 转义，防止 schema 文本注入
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // 单个字段 -> 输入控件 HTML（含内联样式）
  function fieldInput(f) {
    var name = esc(f.key);
    var required = f.required ? ' required' : '';
    var ctrl = ' style="' + STY.ctrl + '"';
    switch (f.type) {
      case 'number': {
        var min = f.min != null ? ' min="' + esc(f.min) + '"' : '';
        var max = f.max != null ? ' max="' + esc(f.max) + '"' : '';
        return '<input type="number" name="' + name + '"' + min + max + required + ' placeholder="数字"' + ctrl + '>';
      }
      case 'boolean':
        return '<input type="checkbox" name="' + name + '"' + required + ctrl + '>';
      case 'date':
        return '<input type="date" name="' + name + '"' + required + ctrl + '>';
      case 'enum': {
        var opts = (f.options || []).map(function (o) {
          return '<option value="' + esc(o) + '">' + esc(o) + '</option>';
        }).join('');
        return '<select name="' + name + '"' + required + ctrl + '><option value="">请选择</option>' + opts + '</select>';
      }
      default:
        return '<input type="text" name="' + name + '"' + required + ' placeholder="文本"' + ctrl + '>';
    }
  }

  // 表头单元格（含必填 / 类型徽标，样式内联）
  function headerCell(f) {
    var req = f.required
      ? '<span style="' + STY.badge + STY.req + '">必填</span>'
      : '<span style="' + STY.badge + STY.opt + '">选填</span>';
    var type = '<span style="' + STY.badge + STY.type + '">' + esc(f.type || 'string') + '</span>';
    return '<th style="' + STY.th + '">' + esc(f.label || f.key) + ' ' + req + ' ' + type + '</th>';
  }

  // 主函数：输入模板 JSON，输出预览表格标签（内联样式）
  function renderTemplatePreview(tpl) {
    if (!tpl || !Array.isArray(tpl.fields)) {
      return '<table class="tp-preview" style="' + STY.table + '"><tbody><tr><td style="' + STY.td + '">无效的模板：缺少 fields 数组</td></tr></tbody></table>';
    }
    var headers = tpl.fields.map(headerCell).join('');
    var sampleRows = [0, 1, 2].map(function () {
      return '<tr>' + tpl.fields.map(function (f) {
        return '<td style="' + STY.td + '">' + fieldInput(f) + '</td>';
      }).join('') + '</tr>';
    }).join('');
    return '<table class="tp-preview" data-template="' + esc(tpl.id || '') + '" style="' + STY.table + '">' +
      '<thead><tr>' + headers + '</tr></thead>' +
      '<tbody>' + sampleRows + '</tbody>' +
      '</table>';
  }

  return renderTemplatePreview;
});

// Node 直接运行时的自检：打印一张示例预览表
if (typeof require !== 'undefined' && require.main === module) {
  var renderTemplatePreview = module.exports;
  var demo = {
    id: 'volunteer_hours',
    name: '志愿时长记录',
    fields: [
      { key: 'activity', label: '活动名称', type: 'string', required: true },
      { key: 'hours', label: '时长(小时)', type: 'number', required: true, min: 0 },
      { key: 'class_name', label: '班级', type: 'string', required: true },
      { key: 'note', label: '备注', type: 'string', required: false }
    ]
  };
  console.log(renderTemplatePreview(demo));
}
