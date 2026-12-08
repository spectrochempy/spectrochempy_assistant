export class StudyNavigation {
  constructor({select, openNotebook, openChat, isChatVisible, sidebarState = () => null, failed}) {
    Object.assign(this, {select, openNotebook, openChat, isChatVisible, sidebarState, failed});
    this.revision = 0;
    this.study = null;
    this.sidebarRevision = 0;
  }
  cancelChat() { this.sidebarRevision++; }
  async go(study, {notebook = false, chat = 'visible', focus = 'notebook'} = {}) {
    const revision = ++this.revision;
    const current = () => revision === this.revision;
    const sidebarRevision = this.sidebarRevision;
    const sidebar = this.sidebarState();
    const chatCurrent = () => current() && sidebarRevision === this.sidebarRevision && sidebar === this.sidebarState();
    const showChat = chat === 'visible' ? this.isChatVisible() : chat;
    this.study = study.folder;
    this.select(study, true);
    try {
      if (notebook) await this.openNotebook(study, current, focus);
      if (chatCurrent() && showChat) await this.openChat(study, chatCurrent, {explicit: chat === true, focus});
    } catch (error) {
      if (current()) this.failed(error, chatCurrent());
    } finally {
      if (current()) this.select(study, false);
    }
  }
}
