export class StudyNavigation {
  constructor({select, openNotebook, openChat, isChatVisible, sidebarState = () => null,
    prepareSwitch = async () => ({closeTabs:false}), finishSwitch = () => {}, rollback = async () => {}, failed}) {
    Object.assign(this, {select, openNotebook, openChat, isChatVisible, sidebarState, prepareSwitch, finishSwitch, rollback, failed});
    this.revision = 0;
    this.study = null;
    this.currentStudy = null;
    this.sidebarRevision = 0;
  }
  cancelChat() { this.sidebarRevision++; }
  async go(study, {notebook = false, chat = 'visible', focus = 'notebook', restore} = {}) {
    const revision = ++this.revision;
    const current = () => revision === this.revision;
    const sidebarRevision = this.sidebarRevision;
    const sidebar = this.sidebarState();
    const chatCurrent = () => current() && sidebarRevision === this.sidebarRevision && sidebar === this.sidebarState();
    const showChat = chat === 'visible' ? this.isChatVisible() : chat;
    const previous = this.currentStudy;
    const changing = previous && previous.folder !== study.folder;
    let transition;
    let committed = !changing;
    this.select(changing ? previous : study, true);
    try {
      if (changing) {
        transition = await this.prepareSwitch(study, current);
        if (!current()) return;
        if (!transition) {await this.rollback(previous, current, restore); return;}
      }
      this.study = study.folder;
      this.currentStudy = study;
      committed = true;
      if (changing) this.select(study, true);
      transition?.resumeInput?.();
      if (notebook) await this.openNotebook(study, current, focus);
      if (chatCurrent() && showChat) await this.openChat(study, chatCurrent, {explicit: chat === true, focus});
      if (current()) this.finishSwitch(study, transition || {closeTabs:!previous});
    } catch (error) {
      if (current()) {
        if (!committed) await this.rollback(previous, current, restore);
        this.failed(error, committed && chatCurrent());
      }
    } finally {
      transition?.release?.();
      if (current()) this.select(this.currentStudy || study, false);
    }
  }
}
