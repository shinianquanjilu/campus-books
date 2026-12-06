/* 前端交互：二次确认、封面预览、字数统计、消息角标轮询 */
document.addEventListener('DOMContentLoaded', function () {
  // 表单二次确认
  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (event) {
      var message = form.getAttribute('data-confirm') || '确认执行该操作？';
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // 封面图片预览：体积与类型在浏览器端先挡一层，服务端仍按魔数复核
  var fileInput = document.querySelector('input[data-preview]');
  var box = document.querySelector('[data-preview-box]');
  var img = document.querySelector('[data-preview-img]');
  var clearBtn = document.querySelector('[data-preview-clear]');
  var allowTypes = ['image/png', 'image/jpeg', 'image/gif', 'image/webp'];

  function resetPreview() {
    if (!box || !img || !fileInput) { return; }
    fileInput.value = '';
    img.removeAttribute('src');
    box.hidden = true;
  }

  if (fileInput && box && img) {
    fileInput.addEventListener('change', function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) {
        resetPreview();
        return;
      }
      if (allowTypes.indexOf(file.type) === -1) {
        window.alert('仅支持 png、jpg、gif、webp 四种图片格式');
        resetPreview();
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        window.alert('图片超过 5MB，请压缩后重新选择');
        resetPreview();
        return;
      }
      img.src = URL.createObjectURL(file);
      box.hidden = false;
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', resetPreview);
  }

  // 文本框字数统计（评价、描述）
  document.querySelectorAll('textarea[maxlength]').forEach(function (area) {
    var limit = parseInt(area.getAttribute('maxlength'), 10);
    var counter = document.createElement('small');
    counter.className = 'hint counter';
    function render() {
      counter.textContent = area.value.length + ' / ' + limit;
    }
    area.insertAdjacentElement('afterend', counter);
    area.addEventListener('input', render);
    render();
  });

  // 评分按钮：选中后同步高亮（兼容不支持 :has 的旧浏览器）
  document.querySelectorAll('.rating-item input').forEach(function (input) {
    input.addEventListener('change', function () {
      document.querySelectorAll('.rating-item').forEach(function (item) {
        item.classList.remove('active');
      });
      input.closest('.rating-item').classList.add('active');
    });
  });
});
