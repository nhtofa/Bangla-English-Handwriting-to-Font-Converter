// Local specimen controls. The textarea and all download links also work without JS.
const text = document.querySelector('#specimen-text');
const size = document.querySelector('#specimen-size');
const output = document.querySelector('#specimen-size-value');
const preset = document.querySelector('#specimen-preset');
const status = document.querySelector('#specimen-status');
const samples = {
  line: text.defaultValue,
  joins: 'ক্ষ জ্ঞ ক্ত স্ব ণ্ড। স্রোত, অঞ্চল, সমুদ্র।',
  digits: '০১২৩৪৫৬৭৮৯ — আজ খাতায় ১২৩ লিখলাম।',
};
function resize() {
  text.style.setProperty('--spec-size', `${size.value}px`);
  output.textContent = `${size.value} px`;
}
size.addEventListener('input', resize);
document.querySelector('#load-sample').addEventListener('click', () => {
  text.value = samples[preset.value];
  status.textContent = `${preset.selectedOptions[0].textContent} loaded into the sample text field.`;
});
resize();
for (const section of document.querySelectorAll('[data-enhancement]')) section.hidden = false;
