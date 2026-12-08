import sys, os, json, copy, tempfile, subprocess
from pathlib import Path
from PySide6.QtCore import Qt,QUrl,QThread,Signal
from PySide6.QtWidgets import *
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget
from engine import probe,command,binary

class Export(QThread):
    progress=Signal(int); result=Signal(str); failed=Signal(str)
    def __init__(self,clips,out,w,h,fit,look):
        super().__init__(); self.args=(clips,out,w,h,fit,look)
    def run(self):
        clips,out,w,h,fit,look=self.args
        try:
            with tempfile.TemporaryDirectory() as td:
                root=Path(td)
                for i,c in enumerate(clips):
                    self.execute(command(c,root/f'{i}.mp4',w,h,fit,look)); self.progress.emit(int(90*(i+1)/len(clips)))
                listing=root/'list.txt'; listing.write_text(''.join(f"file '{i}.mp4'\n" for i in range(len(clips))),encoding='utf-8')
                final=root/'final.mp4'; self.execute([binary('ffmpeg'),'-nostdin','-y','-f','concat','-safe','0','-i',str(listing),'-c','copy','-movflags','+faststart',str(final)])
                import shutil
                shutil.copyfile(final,out)
            self.progress.emit(100); self.result.emit(out)
        except Exception as e: self.failed.emit(str(e))
    def execute(self,args):
        p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if p.returncode: raise RuntimeError(p.stderr[-3500:])

class Studio(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('ReelStudio AI | 1.0.1'); self.resize(1200,780); self.clips=[]; self.worker=None
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        toolbar=QHBoxLayout(); layout.addLayout(toolbar)
        for text,fn in [('Import videos',self.add),('Open project',self.open),('Save project',self.save),('Export MP4',self.export)]:
            b=QPushButton(text); b.clicked.connect(fn); toolbar.addWidget(b)
        toolbar.addStretch()
        split=QSplitter(); layout.addWidget(split,1)
        left=QWidget(); ll=QVBoxLayout(left); ll.addWidget(QLabel('MEDIA / CLIP SEQUENCE')); self.list=QListWidget(); ll.addWidget(self.list); split.addWidget(left)
        center=QWidget(); cl=QVBoxLayout(center); self.video=QVideoWidget(); cl.addWidget(self.video,1)
        self.player=QMediaPlayer(self); self.audio=QAudioOutput(self); self.player.setAudioOutput(self.audio); self.player.setVideoOutput(self.video)
        self.seek=QSlider(Qt.Orientation.Horizontal); cl.addWidget(self.seek); self.seek.sliderMoved.connect(self.player.setPosition); self.player.durationChanged.connect(lambda d:self.seek.setRange(0,d)); self.player.positionChanged.connect(self.position)
        controls=QHBoxLayout(); cl.addLayout(controls); self.clock=QLabel('0.00 s'); controls.addWidget(self.clock)
        for t,f in [('Play',self.player.play),('Pause',self.player.pause),('Set IN',lambda:self.start.setValue(self.player.position()/1000)),('Set OUT',lambda:self.end.setValue(self.player.position()/1000))]:
            b=QPushButton(t); b.clicked.connect(f); controls.addWidget(b)
        split.addWidget(center)
        right=QWidget(); form=QFormLayout(right); form.addRow(QLabel('CLIP PROPERTIES'))
        self.start=QDoubleSpinBox(); self.end=QDoubleSpinBox()
        for s in [self.start,self.end]: s.setDecimals(3); s.setRange(0,864000); s.setSuffix(' s')
        form.addRow('In point',self.start); form.addRow('Out point',self.end)
        self.speed=QComboBox(); self.speed.addItems(['0.5','0.75','1.0','1.25','1.5','2.0']); self.speed.setCurrentText('1.0'); form.addRow('Speed',self.speed)
        b=QPushButton('Apply clip changes'); b.clicked.connect(self.apply); form.addRow(b)
        form.addRow(QLabel('EXPORT SETTINGS'))
        self.aspect=QComboBox(); self.aspect.addItems(['9:16','16:9','1:1','4:5']); form.addRow('Aspect',self.aspect)
        self.res=QComboBox(); self.res.addItems(['1080p','4K','720p']); form.addRow('Resolution',self.res)
        self.fit=QComboBox(); self.fit.addItems(['Fit','Fill']); form.addRow('Framing',self.fit)
        self.look=QComboBox(); self.look.addItems(['Original','Monochrome','Vivid','Warm']); form.addRow('Filter',self.look)
        split.addWidget(right); split.setSizes([250,650,270]); self.list.currentRowChanged.connect(self.select)
        layout.addWidget(QLabel('TIMELINE • ordered clips (single video track)'))
        self.timeline=QListWidget(); self.timeline.setFlow(QListView.Flow.LeftToRight); self.timeline.setFixedHeight(75); layout.addWidget(self.timeline); self.timeline.currentRowChanged.connect(self.list.setCurrentRow)
        bar=QHBoxLayout(); layout.addLayout(bar)
        for t,f in [('Split at playhead',self.cut),('Move left',lambda:self.move(-1)),('Move right',lambda:self.move(1)),('Remove clip',self.remove)]:
            b=QPushButton(t); b.clicked.connect(f); bar.addWidget(b)
        self.progress=QProgressBar(); layout.addWidget(self.progress); self.statusBar().showMessage('Import a video to begin. Preview shows original source; export applies edits.')
    def error(self,e): QMessageBox.warning(self,'ReelStudio AI',str(e))
    def position(self,p): self.seek.setValue(p); self.clock.setText(f'{p/1000:.2f} s')
    def refresh(self,i=0):
        self.list.blockSignals(True); self.timeline.blockSignals(True); self.list.clear(); self.timeline.clear()
        for c in self.clips:
            name=Path(c['path']).name; self.list.addItem(name); self.timeline.addItem(f"{name}\n{(c['end']-c['start'])/c['speed']:.2f}s")
        self.list.blockSignals(False); self.timeline.blockSignals(False)
        if self.clips: self.list.setCurrentRow(max(0,min(i,len(self.clips)-1)))
        else: self.player.stop(); self.player.setSource(QUrl())
    def add(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Import videos','','Video (*.mp4 *.mov *.mkv *.avi *.webm *.m4v);;All files (*)')
        for p in paths:
            try:
                d,a=probe(p); self.clips.append(dict(path=p,start=0,end=d,duration=d,audio=a,speed=1.0))
            except Exception as e:self.error(e)
        self.refresh()
    def select(self,i):
        if not 0<=i<len(self.clips):return
        c=self.clips[i]; self.player.stop(); self.player.setSource(QUrl.fromLocalFile(c['path'])); self.start.setValue(c['start']); self.end.setValue(c['end']); self.speed.setCurrentText(str(c['speed'])); self.timeline.blockSignals(True); self.timeline.setCurrentRow(i); self.timeline.blockSignals(False)
    def apply(self):
        i=self.list.currentRow()
        if i<0:return
        c=self.clips[i]; a,b=self.start.value(),self.end.value()
        if not 0<=a<b<=c['duration']+.001: self.error('Invalid trim range.'); return
        c.update(start=a,end=min(b,c['duration']),speed=float(self.speed.currentText())); self.refresh(i)
    def cut(self):
        i=self.list.currentRow()
        if i<0:return
        c=self.clips[i]; p=self.player.position()/1000
        if not c['start']<p<c['end']: self.error('Playhead must be inside the clip.');return
        other=dict(c,start=p); c['end']=p; self.clips.insert(i+1,other); self.refresh(i)
    def move(self,d):
        i=self.list.currentRow(); j=i+d
        if 0<=i<len(self.clips) and 0<=j<len(self.clips): self.clips[i],self.clips[j]=self.clips[j],self.clips[i]; self.refresh(j)
    def remove(self):
        i=self.list.currentRow()
        if i>=0:self.clips.pop(i); self.refresh(i)
    def save(self):
        p,_=QFileDialog.getSaveFileName(self,'Save project','','ReelStudio project (*.json)')
        if p:
            try: Path(p).write_text(json.dumps({'clips':self.clips,'settings':[x.currentText() for x in [self.aspect,self.res,self.fit,self.look]]},indent=2),encoding='utf-8')
            except Exception as e:self.error(e)
    def open(self):
        p,_=QFileDialog.getOpenFileName(self,'Open project','','ReelStudio project (*.json)')
        if p:
            try:
                d=json.loads(Path(p).read_text(encoding='utf-8')); clips=d['clips']
                for c in clips:
                    dur,a=probe(c['path']); assert 0<=c['start']<c['end']<=dur+.001 and .5<=c['speed']<=2; c.update(duration=dur,audio=a)
                self.clips=clips
                for x,v in zip([self.aspect,self.res,self.fit,self.look],d['settings']):x.setCurrentText(v)
                self.refresh()
            except Exception as e:self.error(e)
    def export(self):
        if self.worker and self.worker.isRunning():return
        if not self.clips:self.error('Import videos first.');return
        p,_=QFileDialog.getSaveFileName(self,'Export video','','MP4 video (*.mp4)')
        if not p:return
        if not p.lower().endswith('.mp4'):p+='.mp4'
        if any(os.path.normcase(os.path.abspath(p))==os.path.normcase(os.path.abspath(c['path'])) for c in self.clips):self.error('Choose a different output file.');return
        n={'720p':720,'1080p':1080,'4K':2160}[self.res.currentText()]; w,h={'9:16':(n,n*16//9),'16:9':(n*16//9,n),'1:1':(n,n),'4:5':(n,n*5//4)}[self.aspect.currentText()]; w=w//2*2;h=h//2*2
        self.progress.setValue(0); self.worker=Export(copy.deepcopy(self.clips),p,w,h,self.fit.currentText(),self.look.currentText()); self.worker.progress.connect(self.progress.setValue); self.worker.failed.connect(self.error); self.worker.result.connect(lambda p:QMessageBox.information(self,'Export complete',p)); self.worker.start()
    def closeEvent(self,e):
        if self.worker and self.worker.isRunning():self.error('Wait for export to finish.');e.ignore()
        else:e.accept()
if __name__=='__main__':
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet('QWidget{background:#20232b;color:#e6e8ef;font-size:13px} QPushButton{background:#363b4b;padding:9px;border-radius:5px} QPushButton:hover{background:#6253ad} QListWidget,QComboBox,QDoubleSpinBox{background:#151821;border:1px solid #424654;padding:5px} QListWidget::item:selected{background:#6353b4} QProgressBar::chunk{background:#7762db}'); window=Studio();window.show();sys.exit(app.exec())
