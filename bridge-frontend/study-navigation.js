export class StudyNavigation {
  constructor({select, openNotebook, prepareSwitch, rollback, failed}) {
    Object.assign(this, {select, openNotebook, prepareSwitch, rollback, failed});
    this.revision = 0;
    this.study = null;
    this.currentStudy = null;
  }

  async go(study, {notebook = false} = {}) {
    const revision = ++this.revision;
    const current = () => revision === this.revision;
    const previous = this.currentStudy;
    const changing = previous && previous.folder !== study.folder;
    let transition;
    let committed = !changing;
    this.select(changing ? previous : study, true);
    try {
      if (changing) {
        transition = await this.prepareSwitch(study, current);
        if (!current()) return;
        if (!transition) {await this.rollback(previous, current); return;}
      }
      this.study = study.folder;
      this.currentStudy = study;
      committed = true;
      if (changing) this.select(study, true);
      transition?.resumeInput?.();
      if (notebook) await this.openNotebook(study, current);
    } catch (error) {
      if (current()) {
        if (!committed) await this.rollback(previous, current);
        this.failed(error);
      }
    } finally {
      transition?.release?.();
      if (current()) this.select(this.currentStudy || study, false);
    }
  }
}

// Document restoration and a /tree/ URL handoff can finish in either order.
// A real visible document wins; the route is only a startup fallback.
export function studyFromStartup(studies, paths, pathname) {
  const match = path => typeof path === 'string' && studies.find(item => path === item.folder || path.startsWith(item.folder + '/'));
  for (const path of paths) {
    const item = match(path);
    if (item) return item;
  }
  const route = pathname.split('/tree/')[1];
  if (!route) return undefined;
  try {return match(decodeURIComponent(route)) || undefined;} catch {return undefined;}
}

// A new gallery study may be created by Desktop after Lab's initial inventory.
export async function discoverNotebookStudy(context,current,inventory,restore) {
  const path = context.path;
  await context.ready;
  if (!current()) return;
  const item = (await inventory()).studies.find(study=>study.notebook===path);
  if (!item || !current()) return;
  await restore(item.folder);
  return current() ? item : undefined;
}
