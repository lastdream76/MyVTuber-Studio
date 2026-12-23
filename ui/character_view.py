from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QImage, QPainter, QColor, QPen, QPixmap, QBrush
from PySide6.QtWidgets import QWidget


class CharacterView(QWidget):
    moved = Signal(float, float)
    scaled = Signal(float)

    def __init__(self):
        super().__init__()
        self.image = QImage()
        self.drag = None
        self.setMinimumSize(360, 260)
        tile = QPixmap(36, 36)
        tile.fill(QColor("#1e202c"))
        p = QPainter(tile)
        p.fillRect(0, 0, 18, 18, QColor("#242735"))
        p.fillRect(18, 18, 18, 18, QColor("#242735"))
        p.end()
        self.checker = QBrush(tile)

    def set_frame(self, frame):
        h, w = frame.shape[:2]
        self.image = QImage(frame.data, w, h, frame.strides[0], QImage.Format_RGBA8888).copy()
        self.update()

    def canvas(self):
        if self.image.isNull():
            return QRectF(self.rect())
        size = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
        return QRectF((self.width()-size.width())/2, (self.height()-size.height())/2,
                      size.width(), size.height())

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#11131c"))
        rect = self.canvas()
        p.save()
        p.setClipRect(rect)
        p.fillRect(rect, self.checker)
        if not self.image.isNull():
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(rect, self.image)
        p.restore()
        p.setPen(QPen(QColor("#414456"), 1))
        p.drawRect(rect)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.canvas().contains(event.position()):
            self.drag = event.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            delta = event.position() - self.drag
            rect = self.canvas()
            self.moved.emit(delta.x()/max(1, rect.width()), delta.y()/max(1, rect.height()))
            self.drag = event.position()

    def mouseReleaseEvent(self, event):
        self.drag = None
        self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, event):
        self.scaled.emit(1.08 if event.angleDelta().y() > 0 else 1/1.08)

