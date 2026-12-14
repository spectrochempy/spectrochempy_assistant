// The renderer runs one foreground operation at a time through perform().
(() => {
  const node = name => document.getElementById('progress-' + name);
  const dialog = node('window'), banner = node('banner'), meter = node('meter');
  const output = node('output'), details = node('details'), toggle = node('toggle');
  const copy = node('copy'), stage = node('stage'), error = node('error');
  const startup = node('startup');
  let active;
  window.assistant.onLabStarting(() => {
    if (active) startup.hidden = false;
  });

  function start(label) {
    // A queued refresh must never replace a diagnostic awaiting dismissal.
    if (!label || dialog.open || active) return;
    const started = performance.now();
    let shown = false;
    node('title').textContent = label;
    stage.textContent = error.textContent = output.textContent = '';
    startup.hidden = stage.hidden = details.hidden = error.hidden = copy.hidden = true;
    details.open = meter.hidden = false;
    meter.removeAttribute('value');
    toggle.textContent = 'Minimize';
    copy.textContent = 'Copy diagnostic';

    function tick() {
      const elapsed = Math.floor((performance.now() - started) / 1000);
      const time = Math.floor(elapsed / 60) + ':' + String(elapsed % 60).padStart(2, '0');
      node('time').textContent = 'Elapsed time ' + time;
      banner.textContent = (stage.textContent || label) + ' · ' + time + ' · Show progress';
    }
    function show() {
      shown = true;
      banner.hidden = true;
      tick();
      if (!dialog.open) dialog.showModal();
    }
    function minimize() {
      dialog.close();
      // Keep the restore control accessible inside an existing modal form.
      (document.querySelector('dialog[open]') || document.body).append(banner);
      banner.hidden = false;
      banner.focus();
    }
    toggle.onclick = minimize;
    dialog.oncancel = event => { event.preventDefault(); minimize(); };
    banner.onclick = show;
    const delay = setTimeout(show, 1000);
    const clock = setInterval(tick, 1000);
    active = {
      append(text) {
        const follow = output.scrollHeight - output.clientHeight - output.scrollTop < 24;
        output.textContent = (output.textContent + text + '\n').slice(-60000);
        details.hidden = false;
        if (follow) output.scrollTop = output.scrollHeight;
        for (const line of text.split('\n')) {
          const step = /^(\d+)\/(\d+) - (.+)$/.exec(line);
          if (!step || +step[1] < 1 || +step[1] > +step[2]) continue;
          stage.hidden = false;
          stage.textContent = 'Step ' + step[1] + ' of ' + step[2] + ' · ' + step[3];
          meter.max = Number(step[2]);
          meter.value = Number(step[1]) - 1;
          tick();
        }
      },
      finish(failure) {
        clearTimeout(delay);
        clearInterval(clock);
        active = undefined;
        startup.hidden = true;
        banner.hidden = true;
        document.body.append(banner);
        if (!failure || !shown) {
          dialog.close();
          return;
        }
        show();
        meter.hidden = true;
        node('title').textContent = 'Operation failed';
        error.hidden = copy.hidden = false;
        error.textContent = failure;
        if (stage.hidden) {
          stage.hidden = false;
          stage.textContent = label;
        }
        toggle.textContent = 'Close';
        toggle.onclick = () => dialog.close();
        dialog.oncancel = null;
        const diagnostic = [label, failure, output.textContent].join('\n');
        copy.onclick = async () => {
          try {
            await navigator.clipboard.writeText(diagnostic);
            copy.textContent = 'Copied';
          } catch {
            details.hidden = false;
            details.open = true;
            output.textContent = diagnostic;
            output.focus();
            window.getSelection().selectAllChildren(output);
            copy.textContent = 'Copy selected text manually';
          }
        };
      },
    };
    return active;
  }
  window.operationProgress = {start, append: text => active?.append(text)};
})();
