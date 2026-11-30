/* 前端交互：删除确认与封面预览 */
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

  // 封面图片预览
  var fileInput = document.querySelector('input[data-preview]');
  var box = document.querySelector('[data-preview-box]');
  var img = document.querySelector('[data-preview-img]');

  if (fileInput && box && img) {
    fileInput.addEventListener('change', function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) {
        box.hidden = true;
        img.removeAttribute('src');
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        window.alert('图片超过 5MB，请压缩后重新选择');
        fileInput.value = '';
        box.hidden = true;
        return;
      }
      img.src = URL.createObjectURL(file);
      box.hidden = false;
    });
  }
});
