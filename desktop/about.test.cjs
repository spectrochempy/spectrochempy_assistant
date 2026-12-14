const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const {showAbout} = require('./about.cjs');

test('About credits the notebook host and opens only the packaged license directory on request', async () => {
  const parent = {};
  const opened = [];
  const errors = [];
  let response = 0;
  const services = {
    app: {getVersion: () => '1.2.3', isPackaged: true, getAppPath: () => __dirname},
    dialog: {
      showMessageBox: async (owner, options) => {
        assert.equal(owner, parent);
        assert.match(options.message, /v1\.2\.3/);
        assert.match(options.detail, /CeCILL-B/);
        assert.match(options.detail, /JupyterLab Desktop.*BSD-3-Clause/);
        assert.equal(options.cancelId, 0);
        return {response};
      },
      showErrorBox: (_, message) => errors.push(message)
    },
    shell: {
      openPath: async folder => { opened.push(folder); return 'Unavailable'; },
      showItemInFolder: file => opened.push(file)
    }
  };
  await showAbout(parent, services);
  assert.deepEqual(opened, []);
  response = 1;
  await showAbout(parent, services);
  assert.deepEqual(opened, [path.join(__dirname, 'licenses')]);
  assert.match(errors[0], /Unavailable/);
  services.app.isPackaged = false;
  await showAbout(parent, services);
  assert.equal(opened[1], path.resolve(__dirname, '../THIRD_PARTY_NOTICES.md'));
});
