"""Control Center desktop DoomBreaker v2 basé sur PySide6."""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..vision.camera import create_source
from ..vision.events import DEFAULT_EVENT_LOG_PATH, EventLog
from ..vision.pipeline import ProcessedFrame, VisionPipeline, annotate_frame
from .config import AppConfig, ConfigStore
from .services import (
    DatasetService,
    FaceProcessingService,
    ImageAnalysisService,
    ModelInfo,
    ModelService,
)


DARK_STYLE = """
QMainWindow, QWidget { background: #0b1118; color: #e7edf3; font-family: Segoe UI, Arial; font-size: 13px; }
QFrame#sidebar { background: #101923; border-right: 1px solid #1f303d; }
QLabel#brand { color: #62f6b2; font-size: 20px; font-weight: 700; padding: 18px 12px; }
QLabel#pageTitle { color: #f3f7fa; font-size: 24px; font-weight: 700; padding-bottom: 8px; }
QLabel#muted { color: #8ea1af; }
QPushButton { background: #172632; border: 1px solid #284352; border-radius: 6px; padding: 8px 12px; color: #e7edf3; }
QPushButton:hover { background: #203846; border-color: #62f6b2; }
QPushButton#primary { background: #137952; border-color: #26b87c; font-weight: 700; }
QPushButton#danger { background: #54242a; border-color: #a8434b; }
QListWidget { background: transparent; border: none; padding: 6px; }
QListWidget::item { padding: 12px 10px; border-radius: 6px; color: #9fb1bd; }
QListWidget::item:selected { background: #183b39; color: #62f6b2; }
QLineEdit, QComboBox, QSpinBox, QTextEdit, QTableWidget { background: #111c25; border: 1px solid #284352; border-radius: 5px; padding: 7px; color: #e7edf3; }
QHeaderView::section { background: #172632; color: #b8c9d3; padding: 6px; border: none; }
QTableWidget { gridline-color: #20333f; }
QSlider::groove:horizontal { height: 4px; background: #29404b; }
QSlider::handle:horizontal { background: #62f6b2; width: 14px; margin: -5px 0; border-radius: 7px; }
QLabel#statValue { color: #62f6b2; font-size: 22px; font-weight: 700; }
QFrame#card { background: #111c25; border: 1px solid #1f3440; border-radius: 8px; }
"""


def frame_to_pixmap(frame: Any) -> QPixmap:
    import cv2

    if frame is None:
        return QPixmap()
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    height, width, channels = rgb.shape
    image = QImage(rgb.data, width, height, channels * width, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(image)


def card(title: str, value: str = "—") -> tuple[QFrame, QLabel]:
    widget = QFrame()
    widget.setObjectName("card")
    layout = QVBoxLayout(widget)
    heading = QLabel(title)
    heading.setObjectName("muted")
    number = QLabel(value)
    number.setObjectName("statValue")
    layout.addWidget(heading)
    layout.addWidget(number)
    return widget, number


class VisionWorker(QObject):
    frame_ready = Signal(object)
    status = Signal(str)
    error = Signal(str)
    finished = Signal(object)

    def __init__(self, source_value: str, model_service: ModelService, config: AppConfig, log_path: Path) -> None:
        super().__init__()
        self.source_value = source_value
        self.model_service = model_service
        self.config = config
        self.log_path = log_path
        self.stop_requested = threading.Event()

    @Slot()
    def run(self) -> None:
        try:
            if not self.config.model_path:
                raise ValueError("Sélectionnez un modèle local dans Model Laboratory.")
            model_path = Path(self.config.model_path)
            detector = self.model_service.engine(
                model_path, self.config.confidence, self.config.iou, self.config.device
            )
            source = create_source(self.source_value, reconnect_delay=0.5, max_reconnect_attempts=5)
            pipeline = VisionPipeline(detector=detector, event_log=EventLog(self.log_path), annotator=annotate_frame)
            self.status.emit("Vision Engine en cours")

            def on_frame(result: ProcessedFrame) -> bool:
                self.frame_ready.emit(result)
                return not self.stop_requested.is_set()

            stats = pipeline.run(source, source_name=self.source_value, on_frame=on_frame, max_empty_reads=3)
            self.finished.emit(stats)
        except Exception as exc:
            self.error.emit(f"{type(exc).__name__}: {exc}")
            self.finished.emit(None)

    def stop(self) -> None:
        self.stop_requested.set()


class ImageAnalysisWorker(QObject):
    """Charge le modèle et analyse une image hors du thread graphique."""

    result = Signal(object, object, object)
    error = Signal(str)
    finished = Signal()

    def __init__(self, image: Any, model_service: ModelService, config: AppConfig) -> None:
        super().__init__()
        self.image = image
        self.model_service = model_service
        self.config = config

    @Slot()
    def run(self) -> None:
        try:
            if not self.config.model_path:
                raise ValueError("Sélectionnez un modèle local dans Model Laboratory.")
            detector = self.model_service.engine(
                Path(self.config.model_path),
                self.config.confidence,
                self.config.iou,
                self.config.device,
            )
            annotated, detections = ImageAnalysisService().analyze(self.image, detector)
            classes = tuple(getattr(detector, "class_names", ()))
            self.result.emit(annotated, detections, classes)
        except Exception as exc:
            self.error.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()


class ModelLoadWorker(QObject):
    """Charge un modèle local hors du thread graphique."""

    loaded = Signal(object)
    error = Signal(str)
    finished = Signal()

    def __init__(self, model_service: ModelService, config: AppConfig, path: Path) -> None:
        super().__init__()
        self.model_service = model_service
        self.config = config
        self.path = path

    @Slot()
    def run(self) -> None:
        try:
            detector = self.model_service.engine(
                self.path,
                self.config.confidence,
                self.config.iou,
                self.config.device,
            )
            self.loaded.emit(tuple(getattr(detector, "class_names", ())))
        except Exception as exc:
            self.error.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()


class FaceProcessingWorker(QObject):
    """Détecte et anonymise une image hors du thread graphique."""

    result = Signal(object, object, object)
    error = Signal(str)
    finished = Signal()

    def __init__(self, image: Any) -> None:
        super().__init__()
        self.image = image

    @Slot()
    def run(self) -> None:
        try:
            result, count, boxes = FaceProcessingService().process(self.image, anonymize=True)
            self.result.emit(result, count, boxes)
        except Exception as exc:
            self.error.emit(f"{type(exc).__name__}: {exc}")
        finally:
            self.finished.emit()


class DashboardPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Dashboard")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        subtitle = QLabel("État observé des composants DoomBreaker. Les valeurs restent vides tant qu'aucun traitement réel n'est lancé.")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)
        grid = QGridLayout()
        self.values: dict[str, QLabel] = {}
        for index, name in enumerate(["Vision Engine", "Modèle", "Source active", "Détections", "Événements", "FPS", "Latence", "Système"]):
            widget, value = card(name)
            self.values[name] = value
            grid.addWidget(widget, index // 4, index % 4)
        layout.addLayout(grid)
        layout.addStretch()

    def update_state(self, *, vision: str | None = None, model: str | None = None, source: str | None = None, detections: str | None = None, events: str | None = None, fps: str | None = None, latency: str | None = None) -> None:
        updates = {"Vision Engine": vision, "Modèle": model, "Source active": source, "Détections": detections, "Événements": events, "FPS": fps, "Latence": latency}
        for key, value in updates.items():
            if value is not None:
                self.values[key].setText(value)
        self.values["Système"].setText("CPU disponible")


class LiveVisionPage(QWidget):
    start_requested = Signal(str)
    stop_requested = Signal()

    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        layout = QVBoxLayout(self)
        title = QLabel("Live Vision")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        controls = QHBoxLayout()
        self.source = QLineEdit(config.source)
        self.source.setPlaceholderText("0, chemin vidéo ou rtsp://…")
        self.start = QPushButton("Démarrer")
        self.start.setObjectName("primary")
        self.stop = QPushButton("Arrêter")
        self.stop.setObjectName("danger")
        controls.addWidget(QLabel("Source"))
        controls.addWidget(self.source, 1)
        controls.addWidget(self.start)
        controls.addWidget(self.stop)
        layout.addLayout(controls)
        self.preview = QLabel("Aucun flux actif")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(720, 420)
        self.preview.setStyleSheet("background:#060a0e; border:1px solid #284352; border-radius:8px;")
        layout.addWidget(self.preview, 1)
        self.info = QLabel("CPU par défaut · seuil et IoU configurables dans System Settings")
        self.info.setObjectName("muted")
        layout.addWidget(self.info)
        self.start.clicked.connect(lambda: self.start_requested.emit(self.source.text().strip()))
        self.stop.clicked.connect(self.stop_requested.emit)

    @Slot(object)
    def show_frame(self, result: ProcessedFrame) -> None:
        pixmap = frame_to_pixmap(result.frame)
        self.preview.setPixmap(pixmap.scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.info.setText(f"Image {result.frame_index} · {len(result.detections)} détection(s) · {result.latency_ms:.2f} ms")


class ImageAnalysisPage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        self.image: Any | None = None
        self.result: Any | None = None
        self.analysis_thread: QThread | None = None
        self.analysis_worker: ImageAnalysisWorker | None = None
        layout = QVBoxLayout(self)
        title = QLabel("Image Analysis")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        actions = QHBoxLayout()
        open_button = QPushButton("Importer une image")
        self.analyze_button = QPushButton("Analyser")
        self.analyze_button.setObjectName("primary")
        export_button = QPushButton("Exporter l'image annotée")
        actions.addWidget(open_button)
        actions.addWidget(self.analyze_button)
        actions.addWidget(export_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.preview = QLabel("Aucune image sélectionnée")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(720, 420)
        self.preview.setStyleSheet("background:#060a0e; border:1px solid #284352; border-radius:8px;")
        layout.addWidget(self.preview, 1)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Classe", "Confiance", "Statut", "x1", "y1", "x2 / y2"]
        )
        layout.addWidget(self.table)
        open_button.clicked.connect(self.open_image)
        self.analyze_button.clicked.connect(self.analyze)
        export_button.clicked.connect(self.export)

    def open_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choisir une image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return
        import cv2

        self.image = cv2.imread(path)
        if self.image is None:
            self.window.error("Image illisible")
            return
        self.result = self.image.copy()
        self.preview.setPixmap(frame_to_pixmap(self.result).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def analyze(self) -> None:
        if self.image is None:
            self.window.error("Importez une image avant l'analyse")
            return
        if self.analysis_thread is not None:
            return
        try:
            if not self.window.config.model_path:
                raise ValueError("Sélectionnez un modèle local dans Model Laboratory.")
            self.analyze_button.setEnabled(False)
            self.analysis_thread = QThread(self)
            self.analysis_worker = ImageAnalysisWorker(
                self.image.copy(), self.window.model_service, self.window.config
            )
            self.analysis_worker.moveToThread(self.analysis_thread)
            self.analysis_thread.started.connect(self.analysis_worker.run)
            self.analysis_worker.result.connect(self._analysis_result)
            self.analysis_worker.error.connect(self.window.error)
            self.analysis_worker.finished.connect(self.analysis_thread.quit)
            self.analysis_worker.finished.connect(self.analysis_worker.deleteLater)
            self.analysis_thread.finished.connect(self._analysis_finished)
            self.analysis_thread.start()
        except Exception as exc:
            self.analyze_button.setEnabled(True)
            self.window.error(str(exc))

    @Slot(object, object, object)
    def _analysis_result(self, image: Any, detections: Any, classes: Any) -> None:
        self.result = image
        self.table.setRowCount(len(detections))
        for row, detection in enumerate(detections):
            x1, y1, x2, y2 = detection.bbox
            values = [
                detection.label,
                f"{detection.confidence:.3f}",
                detection.assessment or "—",
                f"{x1:.1f}",
                f"{y1:.1f}",
                f"{x2:.1f} / {y2:.1f}",
            ]
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem(value))
        self.preview.setPixmap(
            frame_to_pixmap(self.result).scaled(
                self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        self.window.statusBar().showMessage(
            f"Analyse terminée · {len(detections)} détection(s) · "
            f"{len(classes)} classe(s) disponible(s)",
            5000,
        )

    @Slot()
    def _analysis_finished(self) -> None:
        if self.analysis_thread is not None:
            self.analysis_thread.deleteLater()
        self.analysis_thread = None
        self.analysis_worker = None
        self.analyze_button.setEnabled(True)

    def export(self) -> None:
        if self.result is None:
            self.window.error("Aucune image annotée à exporter")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exporter l'image", "annotated.png", "PNG (*.png);;JPEG (*.jpg)")
        if path:
            import cv2
            cv2.imwrite(path, self.result)


class FacePage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        self.image: Any | None = None
        self.result: Any | None = None
        self.face_thread: QThread | None = None
        self.face_worker: FaceProcessingWorker | None = None
        layout = QVBoxLayout(self)
        title = QLabel("Face Processing")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        note = QLabel("Détection et anonymisation ponctuelles uniquement. Aucune identification biométrique.")
        note.setObjectName("muted")
        layout.addWidget(note)
        actions = QHBoxLayout()
        open_button = QPushButton("Importer une image")
        self.process_button = QPushButton("Détecter et flouter")
        self.process_button.setObjectName("primary")
        export_button = QPushButton("Exporter")
        actions.addWidget(open_button)
        actions.addWidget(self.process_button)
        actions.addWidget(export_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.preview = QLabel("Aucune image sélectionnée")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(720, 420)
        self.preview.setStyleSheet("background:#060a0e; border:1px solid #284352; border-radius:8px;")
        layout.addWidget(self.preview, 1)
        self.count = QLabel("Visages détectés : —")
        layout.addWidget(self.count)
        open_button.clicked.connect(self.open_image)
        self.process_button.clicked.connect(self.process)
        export_button.clicked.connect(self.export)

    def open_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choisir une image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if path:
            import cv2
            self.image = cv2.imread(path)
            if self.image is None:
                self.window.error("Image illisible")
            else:
                self.preview.setPixmap(frame_to_pixmap(self.image).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def process(self) -> None:
        if self.image is None:
            self.window.error("Importez une image avant le traitement")
            return
        if self.face_thread is not None:
            return
        try:
            self.process_button.setEnabled(False)
            self.face_thread = QThread(self)
            self.face_worker = FaceProcessingWorker(self.image.copy())
            self.face_worker.moveToThread(self.face_thread)
            self.face_thread.started.connect(self.face_worker.run)
            self.face_worker.result.connect(self._face_result)
            self.face_worker.error.connect(self.window.error)
            self.face_worker.finished.connect(self.face_thread.quit)
            self.face_worker.finished.connect(self.face_worker.deleteLater)
            self.face_thread.finished.connect(self._face_finished)
            self.face_thread.start()
        except Exception as exc:
            self.process_button.setEnabled(True)
            self.window.error(str(exc))

    @Slot(object, object, object)
    def _face_result(self, image: Any, count: int, boxes: Any) -> None:
        self.result = image
        self.count.setText(f"Visages détectés : {count} · anonymisation active")
        self.preview.setPixmap(
            frame_to_pixmap(self.result).scaled(
                self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        self.window.statusBar().showMessage(f"{count} visage(s) localisé(s)", 5000)

    @Slot()
    def _face_finished(self) -> None:
        if self.face_thread is not None:
            self.face_thread.deleteLater()
        self.face_thread = None
        self.face_worker = None
        self.process_button.setEnabled(True)

    def export(self) -> None:
        if self.result is None:
            self.window.error("Aucune image traitée à exporter")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exporter l'image", "faces_anonymized.png", "PNG (*.png);;JPEG (*.jpg)")
        if path:
            import cv2
            cv2.imwrite(path, self.result)


class ModelsPage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        self.load_thread: QThread | None = None
        self.load_worker: ModelLoadWorker | None = None
        layout = QVBoxLayout(self)
        title = QLabel("Model Laboratory")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        note = QLabel("Catalogue local uniquement. Aucun modèle n'est téléchargé automatiquement.")
        note.setObjectName("muted")
        layout.addWidget(note)
        actions = QHBoxLayout()
        refresh = QPushButton("Actualiser")
        choose = QPushButton("Sélectionner le modèle")
        self.load = QPushButton("Charger et afficher les classes")
        actions.addWidget(refresh)
        actions.addWidget(choose)
        actions.addWidget(self.load)
        actions.addStretch()
        layout.addLayout(actions)
        self.list = QListWidget()
        layout.addWidget(self.list)
        self.classes = QLabel("Classes disponibles : —")
        self.classes.setObjectName("muted")
        layout.addWidget(self.classes)
        refresh.clicked.connect(self.refresh)
        choose.clicked.connect(self.choose)
        self.load.clicked.connect(self.load_model)
        self.refresh()

    def refresh(self) -> None:
        self.list.clear()
        for info in self.window.model_service.list_models():
            profile = f" · profil: {info.profile.name}" if info.profile else " · profil: non défini"
            item = QListWidgetItem(
                f"{info.name} · {info.size_bytes / 1_000_000:.1f} MB{profile} · {info.path}"
            )
            item.setData(Qt.UserRole, str(info.path))
            self.list.addItem(item)
        if self.list.count() == 0:
            self.list.addItem("Aucun modèle local trouvé dans model/weights")

    def choose(self) -> None:
        item = self.list.currentItem()
        if item and item.data(Qt.UserRole):
            self.window.config.model_path = item.data(Qt.UserRole)
            self.window.save_config()
            self.window.dashboard.update_state(model=Path(self.window.config.model_path).name)

    def load_model(self) -> None:
        if self.load_thread is not None:
            return
        if not self.window.config.model_path:
            self.window.error("Sélectionnez un modèle local avant le chargement")
            return
        self.load.setEnabled(False)
        self.load_thread = QThread(self)
        self.load_worker = ModelLoadWorker(
            self.window.model_service,
            self.window.config,
            Path(self.window.config.model_path),
        )
        self.load_worker.moveToThread(self.load_thread)
        self.load_thread.started.connect(self.load_worker.run)
        self.load_worker.loaded.connect(self._show_classes)
        self.load_worker.error.connect(self.window.error)
        self.load_worker.finished.connect(self.load_thread.quit)
        self.load_worker.finished.connect(self.load_worker.deleteLater)
        self.load_thread.finished.connect(self._load_finished)
        self.load_thread.start()

    @Slot(object)
    def _show_classes(self, classes: Any) -> None:
        names = ", ".join(classes) if classes else "aucune classe exposée"
        self.classes.setText(f"Classes disponibles : {names}")

    @Slot()
    def _load_finished(self) -> None:
        if self.load_thread is not None:
            self.load_thread.deleteLater()
        self.load_thread = None
        self.load_worker = None
        self.load.setEnabled(True)


class DatasetPage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        title = QLabel("Dataset Laboratory")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        note = QLabel("Import local uniquement. Les téléchargements et entraînements sont réservés à une phase ultérieure.")
        note.setObjectName("muted")
        layout.addWidget(note)
        self.images = QListWidget()
        layout.addWidget(self.images, 1)
        button = QPushButton("Importer des images")
        layout.addWidget(button)
        button.clicked.connect(self.import_images)
        self.refresh()

    def service(self) -> DatasetService:
        return DatasetService(Path(self.window.config.datasets_dir))

    def refresh(self) -> None:
        self.images.clear()
        for path in self.service().list_images():
            self.images.addItem(str(path))

    def import_images(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Importer des images", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
        for path in paths:
            try:
                self.service().import_image(Path(path))
            except Exception as exc:
                self.window.error(str(exc))
        self.refresh()


class EventsPage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        title = QLabel("Events & Alerts")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Heure", "Source", "Image", "Classe(s)", "Statut(s)", "Confiance max"]
        )
        layout.addWidget(self.table)
        refresh = QPushButton("Actualiser le journal")
        layout.addWidget(refresh)
        refresh.clicked.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        self.table.setRowCount(0)
        try:
            events = EventLog(Path(self.window.config.storage_dir) / "events.jsonl").read()
            for event in events[-self.window.config.recent_events :][::-1]:
                row = self.table.rowCount()
                self.table.insertRow(row)
                labels = ", ".join(d.label for d in event.detections) or "aucune"
                assessments = ", ".join(
                    d.assessment or "—" for d in event.detections
                ) or "—"
                confidence = max((d.confidence for d in event.detections), default=0.0)
                values = [
                    event.timestamp.isoformat(),
                    event.source,
                    str(event.frame),
                    labels,
                    assessments,
                    f"{confidence:.2f}",
                ]
                for col, value in enumerate(values):
                    self.table.setItem(row, col, QTableWidgetItem(value))
        except Exception as exc:
            self.window.error(f"Journal illisible : {exc}")


class SettingsPage(QWidget):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        title = QLabel("System Settings")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        form = QFormLayout()
        self.confidence = QLineEdit(str(window.config.confidence))
        self.iou = QLineEdit(str(window.config.iou))
        self.device = QComboBox()
        self.device.addItems(["cpu", "0"])
        self.device.setCurrentText(window.config.device)
        self.storage = QLineEdit(window.config.storage_dir)
        self.datasets = QLineEdit(window.config.datasets_dir)
        form.addRow("Confiance", self.confidence)
        form.addRow("IoU", self.iou)
        form.addRow("Périphérique", self.device)
        form.addRow("Stockage", self.storage)
        form.addRow("Datasets", self.datasets)
        layout.addLayout(form)
        save = QPushButton("Enregistrer")
        save.setObjectName("primary")
        layout.addWidget(save)
        layout.addStretch()
        save.clicked.connect(self.save)

    def save(self) -> None:
        try:
            self.window.config.confidence = float(self.confidence.text())
            self.window.config.iou = float(self.iou.text())
            self.window.config.device = self.device.currentText()
            self.window.config.storage_dir = self.storage.text()
            self.window.config.datasets_dir = self.datasets.text()
            self.window.save_config()
            self.window.statusBar().showMessage("Configuration enregistrée", 3000)
        except ValueError:
            self.window.error("Confiance et IoU doivent être numériques")


class MainWindow(QMainWindow):
    def __init__(self, config_store: ConfigStore | None = None) -> None:
        super().__init__()
        self.setWindowTitle("DoomBreaker · Vision Control Center")
        self.resize(1380, 860)
        self.config_store = config_store or ConfigStore()
        self.config = self.config_store.load()
        roots = [Path(__file__).resolve().parents[1] / "model" / "weights"]
        if self.config.storage_dir:
            roots.append(Path(self.config.storage_dir) / "models")
        self.model_service = ModelService(roots)
        self.thread: QThread | None = None
        self.worker: VisionWorker | None = None
        self.dashboard = DashboardPage()
        self.live = LiveVisionPage(self.config)
        self.image = ImageAnalysisPage(self)
        self.face = FacePage(self)
        self.models = ModelsPage(self)
        self.datasets = DatasetPage(self)
        self.events = EventsPage(self)
        self.settings = SettingsPage(self)
        self.pages = [self.dashboard, self.live, self.image, self.face, self.models, self.datasets, self.events, self.settings]
        self._build_ui()
        self.live.start_requested.connect(self.start_vision)
        self.live.stop_requested.connect(self.stop_vision)

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        side_layout = QVBoxLayout(sidebar)
        brand = QLabel("DOOMBREAKER\nVISION CENTER")
        brand.setObjectName("brand")
        side_layout.addWidget(brand)
        self.navigation = QListWidget()
        for name in ["Dashboard", "Live Vision", "Image Analysis", "Face Processing", "Model Laboratory", "Dataset Laboratory", "Events & Alerts", "System Settings"]:
            self.navigation.addItem(name)
        side_layout.addWidget(self.navigation, 1)
        version = QLabel("V2 · CPU ready · offline")
        version.setObjectName("muted")
        side_layout.addWidget(version)
        self.stack = QStackedWidget()
        for page in self.pages:
            self.stack.addWidget(page)
        self.navigation.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Prêt · aucun traitement actif")

    def save_config(self) -> None:
        self.config_store.save(self.config)

    def current_detector(self) -> Any:
        if not self.config.model_path:
            raise ValueError("Sélectionnez un modèle dans Model Laboratory.")
        return self.model_service.engine(
            Path(self.config.model_path),
            self.config.confidence,
            self.config.iou,
            self.config.device,
        )

    @Slot(str)
    def start_vision(self, source_value: str) -> None:
        if self.thread is not None:
            return
        if not source_value:
            self.error("Indiquez une source vidéo")
            return
        self.config.source = source_value
        self.save_config()
        self.thread = QThread(self)
        self.worker = VisionWorker(source_value, self.model_service, self.config, Path(self.config.storage_dir) / "events.jsonl")
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.frame_ready.connect(self.live.show_frame)
        self.worker.frame_ready.connect(self._update_dashboard_frame)
        self.worker.status.connect(self.statusBar().showMessage)
        self.worker.error.connect(self.error)
        self.worker.finished.connect(self._vision_finished)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self._clear_worker)
        self.dashboard.update_state(vision="RUNNING", source=source_value, model=Path(self.config.model_path).name if self.config.model_path else "—")
        self.thread.start()

    @Slot()
    def stop_vision(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.statusBar().showMessage("Arrêt demandé…")

    @Slot(object)
    def _vision_finished(self, stats: Any) -> None:
        if stats is not None:
            self.dashboard.update_state(vision="STOPPED", detections=str(stats.frames_processed), events=str(stats.events_written), fps=f"{stats.fps:.2f}", latency=f"{stats.average_latency_ms:.2f} ms")
        self.events.refresh()

    @Slot()
    def _clear_worker(self) -> None:
        if self.thread is not None:
            self.thread.deleteLater()
        self.thread = None
        self.worker = None
        self.dashboard.update_state(vision="STOPPED")

    @Slot(object)
    def _update_dashboard_frame(self, result: ProcessedFrame) -> None:
        self.dashboard.update_state(detections=str(len(result.detections)), latency=f"{result.latency_ms:.2f} ms")

    def error(self, message: str) -> None:
        self.statusBar().showMessage(message, 8000)
        QMessageBox.warning(self, "DoomBreaker", message)

    def closeEvent(self, event: Any) -> None:
        self.stop_vision()
        if self.thread is not None and self.thread.isRunning():
            if not self.thread.wait(3000):
                self.error("Arrêt du Vision Engine en cours ; fermeture annulée")
                event.ignore()
                return
        for thread in (self.image.analysis_thread, self.face.face_thread, self.models.load_thread):
            if thread is not None and thread.isRunning() and not thread.wait(3000):
                self.error("Une opération de modèle est encore en cours ; fermeture annulée")
                event.ignore()
                return
        self.save_config()
        event.accept()


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DoomBreaker Vision Control Center")
    parser.add_argument("--config", type=Path, default=None, help="chemin de configuration JSON")
    args = parser.parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLE)
    window = MainWindow(ConfigStore(args.config) if args.config else None)
    window.show()
    return app.exec()


__all__ = ["MainWindow", "run"]
