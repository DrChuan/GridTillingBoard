import sys
import random
import math
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QRadioButton, QComboBox, QButtonGroup, QFileDialog, QMessageBox, QColorDialog, QDialog, QAction, QLineEdit, QSpinBox, QLabel, QCheckBox, QVBoxLayout, QHBoxLayout
from PyQt5.QtGui import QPainter, QColor, QPen, QBrush, QImage
from PyQt5.QtCore import Qt, QPointF, QRect
import copy

# -------------------- 常量定义 --------------------
class GridType:
    SQUARE = 0
    TRIANGLE = 1

class Mode:
    DRAW = 0
    SELECT_SINGLE = 1
    SELECT_MULTI = 2

class TempModeType:
    V_99666 = 0
    V_96966 = 1
    F_99666_1 = 2
    F_99666_2 = 3
    F_99666_3 = 4
    F_99666_96966 = 5
    F_96966_666666 = 6

COLOR_PALETTE = [
    QColor("#e6194b"), QColor("#3cb44b"), QColor("#ffe119"),
    QColor("#0082c8"), QColor("#f58231"), QColor("#911eb4"),
    QColor("#46f0f0"), QColor("#f032e6"), QColor("#d2f53c"),
    QColor("#fabebe"), QColor("#008080"), QColor("#e6beff"),
    QColor("#aa6e28"), QColor("#fffac8"), QColor("#800000")
]
COLOR_DISPLAY_NUM = 11  # 显示在界面上的颜色按钮数量

BACKGROUND_COLOR = QColor("#fafafa")  # 默认背景色
GRID_COLOR = QColor("#cccccc")  # 默认网格色

GRID_SIZE = 40  # 网格大小

# -------------------- 多边形类 --------------------
class Polygon:
    def __init__(self, points, color=None):
        self.points = points
        self.color = color if color else random.choice(COLOR_PALETTE)

    def move(self, dx, dy, grid_size, grid_type):
        new_points = []
        for p in self.points:
            x = p.x() + dx
            y = p.y() + dy
            if grid_type == GridType.SQUARE:
                x = round(x / grid_size) * grid_size
                y = round(y / grid_size) * grid_size
            else:
                row = round(y / (grid_size * 0.866))
                col = round((x - (row % 2) * grid_size / 2) / grid_size)
                y = row * grid_size * 0.866
                x = col * grid_size + (row % 2) * grid_size / 2
            new_points.append(QPointF(x, y))
        self.points = new_points

    def rotate(self, angle_deg, center):
        angle = math.radians(angle_deg)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        new_points = []
        for p in self.points:
            dx = p.x() - center.x()
            dy = p.y() - center.y()
            x_new = dx * cos_a - dy * sin_a + center.x()
            y_new = dx * sin_a + dy * cos_a + center.y()
            new_points.append(QPointF(x_new, y_new))
        self.points = new_points

    def contains_point(self, pt, tolerance=2):
        """
        判断点 pt 是否在多边形内部或靠近边。
        改进：增加 tolerance，兼顾点在边上的情况。
        """
        n = len(self.points)
        x, y = pt.x(), pt.y()
        
        # 1. 检查是否靠近边
        for i in range(n):
            p1 = self.points[i]
            p2 = self.points[(i + 1) % n]
            if self.point_near_line(pt, p1, p2, tolerance):
                return True
        
        # 2. 射线法判断点是否在多边形内部
        inside = False
        p1x, p1y = self.points[0].x(), self.points[0].y()
        for i in range(n + 1):
            p2x, p2y = self.points[i % n].x(), self.points[i % n].y()
            if y > min(p1y, p2y):
                if y <= max(p1y, p2y):
                    if x <= max(p1x, p2x):
                        if p1y != p2y:
                            xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                        if p1x == p2x or x <= xinters:
                            inside = not inside
            p1x, p1y = p2x, p2y

        return inside


    def point_near_line(self, pt, p1, p2, tol):
        px, py = pt.x(), pt.y()
        x1, y1 = p1.x(), p1.y()
        x2, y2 = p2.x(), p2.y()
        dx, dy = x2-x1, y2-y1
        if dx==0 and dy==0:
            return (px-x1)**2 + (py-y1)**2 <= tol**2
        t = max(0, min(1, ((px-x1)*dx + (py-y1)*dy)/(dx*dx + dy*dy)))
        closest_x = x1 + t*dx
        closest_y = y1 + t*dy
        return (px-closest_x)**2 + (py-closest_y)**2 <= tol**2

# -------------------- 主画布类 --------------------
class Canvas(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("网格绘图工具")
        self.setGeometry(100, 100, 1000, 650)

        self.grid_type = GridType.SQUARE
        self.grid_size = GRID_SIZE
        self.mode = Mode.DRAW
        self.do_drag = False

        self.polygons = []
        self.current_points = []
        self.selected_polygon = None
        self.selected_polygons = []
        self.preview_point = None

        self.multi_select_rect_start = None
        self.multi_select_rect_end = None

        self.undo_stack = []
        self.redo_stack = []
        self.redo_stack_tmp = []

        # 设置背景色
        palette = self.palette()
        palette.setColor(self.backgroundRole(), BACKGROUND_COLOR)
        self.setPalette(palette)

        self.grid_color = GRID_COLOR

        self.temp_mode = False
        self.temp_mode_type = TempModeType.V_99666

        # -------------------- UI --------------------
        # 绘制/选择模式单选框
        self.draw_radio = QRadioButton("绘制模式", self)
        self.draw_radio.move(10,10)
        self.draw_radio.setChecked(True)
        self.select_radio = QRadioButton("单选模式", self)
        self.select_multi_radio = QRadioButton("多选模式", self)
        self.select_radio.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.select_radio.move(100,10)
        self.select_multi_radio.move(200,10)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.draw_radio, Mode.DRAW)
        self.mode_group.addButton(self.select_radio, Mode.SELECT_SINGLE)
        self.mode_group.addButton(self.select_multi_radio, Mode.SELECT_MULTI)
        self.mode_group.buttonClicked[int].connect(self.change_mode)

        # 网格类型下拉框
        self.grid_selector = QComboBox(self)
        self.grid_selector.addItems(["正方形网格","正三角形网格"])
        self.grid_selector.move(320,10)
        self.grid_selector.currentIndexChanged.connect(self.change_grid)
        self.grid_selector.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # 颜色按钮
        self.color_buttons = []
        for i,color in enumerate(COLOR_PALETTE[:COLOR_DISPLAY_NUM]):
            btn = QPushButton("", self)
            btn.setStyleSheet(f"background-color:{color.name()}")
            btn.move(500+i*30,10)
            btn.clicked.connect(lambda _,c=color:self.set_selected_color(c))
            self.color_buttons.append(btn)
        user_def_btn = QPushButton("自定义色", self)
        user_def_btn.move(500+COLOR_DISPLAY_NUM*30,10)
        user_def_btn.clicked.connect(self.choose_custom_color)
        self.color_buttons.append(user_def_btn)

        # 菜单
        self.menu_bar = self.menuBar()
        file_menu = self.menu_bar.addMenu("文件")
        save_action = file_menu.addAction("保存画布")
        load_action = file_menu.addAction("加载画布")
        export_shape_action = file_menu.addAction("导出选中多边形为PNG")
        export_shape_action.triggered.connect(self.on_btn_export_shape_png)
        save_action.triggered.connect(self.save_shapes)
        load_action.triggered.connect(self.load_shapes)
        self.undo_action = file_menu.addAction("撤销")
        self.redo_action = file_menu.addAction("重做")
        self.undo_action.triggered.connect(self.undo)
        self.redo_action.triggered.connect(self.redo)
        select_by_list_action = file_menu.addAction("列表选择多边形")
        select_by_list_action.triggered.connect(self.select_by_list)
        set_background_action = file_menu.addAction("设置背景色")
        set_background_action.triggered.connect(self.set_background_color)
        set_grid_color_action = file_menu.addAction("设置网格色")
        set_grid_color_action.triggered.connect(self.set_grid_color)
        temp_menu = self.menu_bar.addMenu("临时模式")
        toggle_temp_mode_action = QAction("临时模式", self, checkable=True)
        temp_menu.addAction(toggle_temp_mode_action)
        toggle_temp_mode_action.triggered.connect(self.toggle_temp_mode)
        temp_menu.addSeparator()
        self.temp_mode_1_action = temp_menu.addAction("顶点99666模式")
        self.temp_mode_1_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.V_99666))
        self.temp_mode_2_action = temp_menu.addAction("顶点96966模式")
        self.temp_mode_2_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.V_96966))
        self.temp_mode_3_action = temp_menu.addAction("面99666模式-1")
        self.temp_mode_3_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.F_99666_1))
        self.temp_mode_4_action = temp_menu.addAction("面99666模式-2")
        self.temp_mode_4_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.F_99666_2))
        self.temp_mode_5_action = temp_menu.addAction("面99666模式-3")
        self.temp_mode_5_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.F_99666_3))
        self.temp_mode_6_action = temp_menu.addAction("面99666-96966模式")
        self.temp_mode_6_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.F_99666_96966))
        self.temp_mode_7_action = temp_menu.addAction("面96966-666666模式")
        self.temp_mode_7_action.triggered.connect(lambda: self.set_temp_mode_type(TempModeType.F_96966_666666))
        self.refresh()
        self.setMenuBar(self.menu_bar)


        # 操作按钮
        # self.copy_button = QPushButton("复制", self)
        # self.copy_button.move(740,10)
        # self.copy_button.clicked.connect(self.copy_selected_polygons)
        # self.delete_button = QPushButton("删除", self)
        # self.delete_button.move(810,10)
        # self.delete_button.clicked.connect(self.delete_selected)
        # self.rotate_button = QPushButton("旋转", self)
        # self.rotate_button.move(880,10)
        # self.rotate_button.clicked.connect(self.rotate_polygon)
        # self.flip_button = QPushButton("水平翻转", self)
        # self.flip_button.move(950, 50)
        # self.flip_button.clicked.connect(self.flip_horizontal)
        # self.clear_button = QPushButton("清空", self)
        # self.clear_button.move(950,10)
        # self.clear_button.clicked.connect(self.clear_canvas)

        # 工具栏
        self.tool_bar = self.addToolBar("工具栏")
        self.tool_bar.addWidget(self.draw_radio)
        self.tool_bar.addWidget(self.select_radio)
        self.tool_bar.addWidget(self.select_multi_radio)
        self.tool_bar.addSeparator()
        self.tool_bar.addWidget(self.grid_selector)
        self.tool_bar.addSeparator()
        self.copy_action = self.tool_bar.addAction("复制")
        self.copy_action.triggered.connect(self.copy_selected_polygons)
        self.delete_action = self.tool_bar.addAction("删除")
        self.delete_action.triggered.connect(self.delete_selected)
        self.rotate_action = self.tool_bar.addAction("旋转")
        self.rotate_action.triggered.connect(self.rotate_polygon_single)
        self.rotate_totally_action = self.tool_bar.addAction("整体旋转")
        self.rotate_totally_action.triggered.connect(self.rotate_polygon_totally)
        self.rotate_totally_action.setEnabled(False)
        self.flip_action = self.tool_bar.addAction("水平翻转")
        self.flip_action.triggered.connect(self.flip_horizontal)
        self.clear_action = self.tool_bar.addAction("清空")
        self.clear_action.triggered.connect(self.on_btn_clear_canvas)
        self.tool_bar.addSeparator()
        self.tool_bar.addAction(self.undo_action)
        self.tool_bar.addAction(self.redo_action)
        self.tool_bar.addSeparator()

        for btn in self.color_buttons:
            self.tool_bar.addWidget(btn)
        
        self.tool_bar.setMovable(False)

        def on_multi_select_changed(checked):
            if checked:
                self.rotate_totally_action.setEnabled(True)
            else:
                self.rotate_totally_action.setEnabled(False)
        self.select_multi_radio.toggled.connect(on_multi_select_changed)


        # self.save_button = QPushButton("保存", self)
        # self.save_button.move(880, 50)
        # self.save_button.clicked.connect(self.save_shapes)
        # self.load_button = QPushButton("加载", self)
        # self.load_button.move(950, 90)
        # self.load_button.clicked.connect(self.load_shapes)

        self.dragging = False
        self.drag_start = None
        self.hover_point = QPointF(0,0)
        self.current_color = None
        self.setMouseTracking(True)

    def toggle_temp_mode(self):
        self.temp_mode = not self.temp_mode
        self.update()

    def set_temp_mode_type(self, mode_type):
        self.temp_mode_type = mode_type
        self.update()

    def refresh(self):
        self.update()
        # 更新undo redo action的可用性
        self.undo_action.setEnabled(len(self.undo_stack) > 0)
        self.redo_action.setEnabled(len(self.redo_stack) > 0)

    # -------------------- UI事件 --------------------
    def set_selected_color(self, color):
        if self.mode==Mode.DRAW:
            self.current_color = color
        else:
            if self.mode==Mode.SELECT_SINGLE:
                if self.selected_polygon and self.selected_polygon.color != color:
                    self.snapshot()
                    self.selected_polygon.color=color
            else:
                do_change = False
                for poly in self.selected_polygons:
                    if poly.color != color:
                        do_change = True
                        break
                if do_change:
                    self.snapshot()
                for poly in self.selected_polygons:
                    poly.color=color
        self.update()

    def snapshot(self):
        """保存当前 shapes 的深拷贝到 undo 栈，并清空 redo 栈"""
        self.undo_stack.append(copy.deepcopy(self.polygons))
        self.redo_stack_tmp = copy.deepcopy(self.redo_stack)
        self.redo_stack.clear()
        self.refresh()

    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(copy.deepcopy(self.polygons))
        self.polygons = self.undo_stack.pop()
        self.selected_polygon=None
        self.selected_polygons=[]
        self.refresh()

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(copy.deepcopy(self.polygons))
        self.polygons = self.redo_stack.pop()
        self.selected_polygon=None
        self.selected_polygons=[]
        self.refresh()

    def change_mode(self, mode_id):
        self.mode = mode_id
        self.selected_polygon=None
        self.selected_polygons=[]
        self.update()

    def change_grid(self, index):
        # 询问用户是否确认切换网格类型
        ans = QMessageBox.question(self, "切换网格类型",
                                   "切换网格类型会清空当前画布，是否继续？",
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans == QMessageBox.No:
            # 恢复下拉框选择
            self.grid_selector.blockSignals(True)
            self.grid_selector.setCurrentIndex(self.grid_type)
            self.grid_selector.blockSignals(False)
            return
        self.clear_canvas()
        self.grid_type = index
        self.update()

    def on_btn_clear_canvas(self):
        ok = QMessageBox.question(self, "清空画布",
                                  "是否清空当前画布？",
                                  QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ok == QMessageBox.Yes:
            self.clear_canvas()

    def clear_canvas(self):        
        self.polygons=[]
        self.current_points=[]
        self.selected_polygon=None
        self.selected_polygons=[]
        self.undo_stack=[]
        self.redo_stack=[]
        self.redo_stack_tmp=[]
        self.refresh()

    # -------------------- 鼠标事件 --------------------
    def snap_to_grid(self,x,y):
        if self.grid_type==GridType.SQUARE:
            return round(x/self.grid_size)*self.grid_size, round(y/self.grid_size)*self.grid_size
        else:
            row = round(y/(self.grid_size*0.866))
            col = round((x-(row%2)*self.grid_size/2)/self.grid_size)
            snap_y = row*self.grid_size*0.866
            snap_x = col*self.grid_size + (row%2)*self.grid_size/2
            return snap_x, snap_y

    def snap_polygon_to_grid(self, poly):
        new_points=[]
        for p in poly.points:
            x,y=self.snap_to_grid(p.x(),p.y())
            new_points.append(QPointF(x,y))
        poly.points=new_points

    def mousePressEvent(self, event):
        x, y = event.x(), event.y()
        snap_x, snap_y = self.snap_to_grid(x, y)
        point = QPointF(snap_x, snap_y)

        if self.mode in [Mode.SELECT_SINGLE, Mode.SELECT_MULTI]:
            clicked_poly = None
            # 倒序遍历，多边形层级优先
            for poly in reversed(self.polygons):
                if poly.contains_point(point, tolerance=6):
                    clicked_poly = poly
                    break

            if clicked_poly:
                if self.mode == Mode.SELECT_SINGLE:
                    self.selected_polygon = clicked_poly
                    self.selected_polygons = []
                #else:  # 多选模式
                    #if clicked_poly not in self.selected_polygons:
                        #self.selected_polygons.remove(clicked_poly)
                    #else:
                    #    self.selected_polygons.append(clicked_poly)
                self.do_drag = False
                if self.mode == Mode.SELECT_SINGLE or (clicked_poly in self.selected_polygons):
                    self.dragging = True
                    self.snapshot()
                    self.drag_start = point
            else:
                # 点击空白处
                if self.mode == Mode.SELECT_SINGLE:
                    self.selected_polygon = None
                elif self.mode == Mode.SELECT_MULTI:
                    pos = event.position() if hasattr(event, "position") else event.pos()
                    self.multi_select_rect_start = (pos.x(), pos.y())
                    self.multi_select_rect_end = (pos.x(), pos.y())
                    #self.update()
                self.dragging = False
                self.drag_start = None

            self.update()
        elif self.mode == Mode.DRAW:
            if event.button() == Qt.LeftButton:
                if self.current_points and point == self.current_points[0] and len(self.current_points) > 2:
                    new_poly = Polygon(self.current_points.copy(), self.current_color)
                    self.snapshot()
                    self.polygons.append(new_poly)
                    self.current_points = []
                else:
                    self.current_points.append(point)
            self.update()



    def mouseMoveEvent(self, event):
        x, y = event.x(), event.y()
        snap_x, snap_y = self.snap_to_grid(x, y)
        self.hover_point = QPointF(snap_x,snap_y)

        if self.mode == Mode.DRAW:
            self.preview_point = QPointF(snap_x, snap_y)
            self.update()
        else:
            self.preview_point = None
        if self.dragging:
            polys_to_drag = [self.selected_polygon] if self.mode==Mode.SELECT_SINGLE else self.selected_polygons
            dx = snap_x - self.drag_start.x()
            dy = snap_y - self.drag_start.y()
            if dx!=0 or dy!=0:
                self.do_drag = True
            for poly in polys_to_drag:
                poly.move(dx, dy, self.grid_size, self.grid_type)
            self.drag_start=QPointF(snap_x,snap_y)
        if self.mode == Mode.SELECT_MULTI and self.multi_select_rect_start:
            pos = event.position() if hasattr(event, "position") else event.pos()
            self.multi_select_rect_end = (pos.x(), pos.y())
            x1, y1 = self.multi_select_rect_start
            x2, y2 = self.multi_select_rect_end
            rect_left = min(x1, x2)
            rect_right = max(x1, x2)
            rect_top = min(y1, y2)
            rect_bottom = max(y1, y2)

            self.selected_polygons = []
            for poly in self.polygons:
                for p in poly.points:
                    if rect_left <= p.x() <= rect_right and rect_top <= p.y() <= rect_bottom:
                        self.selected_polygons.append(poly)
                        break
        self.update()

    def mouseReleaseEvent(self,event):
        if self.mode in [Mode.SELECT_MULTI, Mode.SELECT_SINGLE] and self.dragging and not self.do_drag:
            self.undo_stack.pop()  # 撤销刚才的快照，因为没有实际拖动
            self.redo_stack = copy.deepcopy(self.redo_stack_tmp)
            self.redo_stack_tmp = []
            self.refresh()
        if self.mode == Mode.SELECT_MULTI and not self.do_drag:
            x, y = event.x(), event.y()
            snap_x, snap_y = self.snap_to_grid(x, y)
            point = QPointF(snap_x, snap_y)
            clicked_poly = None
            # 倒序遍历，多边形层级优先
            for poly in reversed(self.polygons):
                if poly.contains_point(point, tolerance=6):
                    clicked_poly = poly
                    break
            if clicked_poly:
                if clicked_poly in self.selected_polygons:
                    self.selected_polygons.remove(clicked_poly)
                else:
                    self.selected_polygons.append(clicked_poly)
            self.update()

        self.dragging=False
        #print("dragging = False")
        self.drag_start=None
        if self.mode == Mode.SELECT_MULTI and self.multi_select_rect_start and self.multi_select_rect_end:
            self.multi_select_rect_start = None
            self.multi_select_rect_end = None
            self.update()

    # -------------------- 操作按钮 --------------------
    def copy_selected_polygons(self):
        """
        复制选中的多边形。
        正方形网格：像素偏移一个格
        三角形网格：在格索引空间偏移一个格，映射回屏幕坐标
        支持单选/多选模式
        """
        polys_to_copy = [self.selected_polygon] if self.mode == Mode.SELECT_SINGLE else self.selected_polygons
        tri_height = math.sqrt(3)/2 * self.grid_size
        new_polygons = []

        for poly in polys_to_copy:
            if not poly or not poly.points:
                continue

            new_points = []

            if self.grid_type == GridType.SQUARE:
                # 正方形网格：像素偏移一个格
                for p in poly.points:
                    new_points.append(QPointF(p.x() + self.grid_size, p.y() + self.grid_size))
            else:
                # 三角形网格：格索引空间偏移
                for p in poly.points:
                    row = round(p.y() / tri_height)
                    col = round((p.x() - (row % 2) * self.grid_size / 2) / self.grid_size)
                    # 偏移一个格子
                    new_row = row
                    new_col = col + 1
                    # 转回屏幕坐标
                    x_new = new_col * self.grid_size + (new_row % 2) * self.grid_size / 2
                    y_new = new_row * tri_height
                    new_points.append(QPointF(x_new, y_new))

            # 创建新多边形对象，保持和原对象同类型
            new_poly = type(poly)(points=new_points, color=poly.color)
            new_polygons.append(new_poly)

        # 添加到画布对象列表
        self.snapshot()
        self.polygons.extend(new_polygons)

        # 单选模式更新选中对象
        if self.mode == Mode.SELECT_SINGLE and new_polygons:
            self.selected_polygon = new_polygons[0]
        elif self.mode == Mode.SELECT_MULTI and new_polygons:
            self.selected_polygons = new_polygons

        self.update()

    def on_btn_export_shape_png(self):
        widget = QDialog(self)
        label_filename = QLabel("文件名（不含扩展名）:", widget)
        lineedit_filename = QLineEdit(widget)
        spinbox_padding = QSpinBox(widget)
        spinbox_padding.setRange(0, 1000)
        spinbox_padding.setValue(GRID_SIZE*2)
        checkbox_grid = QCheckBox("包含网格", widget, checked=True)
        btn_export = QPushButton("导出", widget)
        vlayout = QVBoxLayout(widget)
        hlayout1 = QHBoxLayout()
        hlayout1.addWidget(label_filename)
        hlayout1.addWidget(lineedit_filename)
        hlayout2 = QHBoxLayout()
        hlayout2.addWidget(QLabel("边距:", widget))
        hlayout2.addWidget(spinbox_padding)
        vlayout.addLayout(hlayout1)
        vlayout.addLayout(hlayout2)
        vlayout.addWidget(checkbox_grid)
        vlayout.addWidget(btn_export)
        widget.setWindowTitle("导出选中多边形为PNG")
        btn_export.clicked.connect(lambda: (
            self.export_shape_png(lineedit_filename.text(),
                                   padding=spinbox_padding.value(),
                                   need_grid=checkbox_grid.isChecked()),
            widget.accept()))
        widget.exec()



    def export_shape_png(self, filename, padding=GRID_SIZE*2, need_grid=True):
        shapes = [self.selected_polygon] if self.mode==Mode.SELECT_SINGLE else self.selected_polygons
        if not shapes or len(shapes)==0:
            QMessageBox.warning(self, "导出失败", "没有选中的多边形！")
            return

         # 计算边界框
        xs, ys = [], []
        for shape in shapes:
            for t in shape.points:
                x, y = t.x(), t.y()
                px, py = int(x), int(y)
                xs.append(px)
                ys.append(py)

        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)

        # 加点 padding
        rect = QRect(xmin - padding, ymin - padding,
                    xmax - xmin + 2 * padding,
                    ymax - ymin + 2 * padding)

        img = self.renderToImage(rect, need_grid)
        img.save(f"{filename}.png", "PNG")


    def delete_selected(self):
        if self.mode==Mode.SELECT_SINGLE:
            if self.selected_polygon and self.selected_polygon in self.polygons:
                self.snapshot()
                self.polygons.remove(self.selected_polygon)
                self.selected_polygon=None
        else:
            self.snapshot()
            for poly in self.selected_polygons:
                if poly in self.polygons:
                    self.polygons.remove(poly)
            self.selected_polygons=[]
        self.update()

    def flip_horizontal(self):
        """
        水平翻转选中的多边形。
        翻转完成后，将最左边的顶点吸附到最近格点，整体平移对齐。
        支持单选和多选模式。
        """
        polys_to_flip = [self.selected_polygon] if self.mode == Mode.SELECT_SINGLE else self.selected_polygons
        if not polys_to_flip:
            return
        self.snapshot()
        for poly in polys_to_flip:
            # 1. 找到多边形水平中心
            min_x = min(p.x() for p in poly.points)
            max_x = max(p.x() for p in poly.points)
            cx = (min_x + max_x) / 2

            # 2. 水平翻转
            flipped_points = [QPointF(2*cx - p.x(), p.y()) for p in poly.points]

            # 3. 选择最左边顶点，吸附到最近格点
            ref = min(flipped_points, key=lambda p: p.x())
            if self.grid_type == GridType.SQUARE:
                snap_x = round(ref.x() / self.grid_size) * self.grid_size
                snap_y = round(ref.y() / self.grid_size) * self.grid_size
            else:
                tri_height = math.sqrt(3)/2 * self.grid_size
                row = round(ref.y() / tri_height)
                col = round((ref.x() - (row % 2) * self.grid_size / 2) / self.grid_size)
                snap_x = col * self.grid_size + (row % 2) * self.grid_size / 2
                snap_y = row * tri_height

            # 4. 平移所有点
            dx = snap_x - ref.x()
            dy = snap_y - ref.y()
            poly.points = [QPointF(p.x() + dx, p.y() + dy) for p in flipped_points]

        self.update()


    def rotate_polygon_single(self):
        self.rotate_polygon(totally=False)

    def rotate_polygon_totally(self):
        self.rotate_polygon(totally=True)

    def rotate_polygon(self, totally=False):
        """
        旋转多边形（像素坐标旋转），旋转完成后把一个顶点吸附到最近格点，
        并整体平移，保证旋转后的多边形仍对齐格点。
        正方形网格：90°旋转
        三角形网格：60°旋转
        支持单选和多选模式
        """
        angle_deg = 90 if self.grid_type == GridType.SQUARE else 60
        angle_rad = math.radians(angle_deg)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)

        polys_to_rotate = [self.selected_polygon] if self.mode == Mode.SELECT_SINGLE else self.selected_polygons

        # 三角形行高
        tri_height = math.sqrt(3)/2 * self.grid_size if self.grid_type == GridType.TRIANGLE else None

        if totally:
            cx = sum(p.x() for poly in polys_to_rotate for p in poly.points) / sum(len(poly.points) for poly in polys_to_rotate)
            cy = sum(p.y() for poly in polys_to_rotate for p in poly.points) / sum(len(poly.points) for poly in polys_to_rotate)

        if len(polys_to_rotate) > 0:
            self.snapshot()
        for poly in polys_to_rotate:
            if not poly:
                continue

            # 1. 旋转中心（使用重心）
            if not totally:
                cx = sum(p.x() for p in poly.points)/len(poly.points)
                cy = sum(p.y() for p in poly.points)/len(poly.points)

            # 2. 旋转多边形（像素坐标）
            rotated_points = []
            for p in poly.points:
                dx = p.x() - cx
                dy = p.y() - cy
                x_new = dx * cos_a - dy * sin_a + cx
                y_new = dx * sin_a + dy * cos_a + cy
                rotated_points.append(QPointF(x_new, y_new))

            # 3. 选择旋转后的第一个顶点，找到最近格点
            ref = rotated_points[0]
            if self.grid_type == GridType.SQUARE:
                snap_x = round(ref.x() / self.grid_size) * self.grid_size
                snap_y = round(ref.y() / self.grid_size) * self.grid_size
            else:
                # 三角形网格
                row = round(ref.y() / tri_height)
                col = round((ref.x() - (row % 2) * self.grid_size / 2) / self.grid_size)
                snap_x = col * self.grid_size + (row % 2) * self.grid_size / 2
                snap_y = row * tri_height

            # 4. 计算平移向量
            dx = snap_x - ref.x()
            dy = snap_y - ref.y()

            # 5. 平移整个多边形
            poly.points = [QPointF(p.x() + dx, p.y() + dy) for p in rotated_points]

        self.update()

    # -------------------- 绘制 --------------------
    def drawGrid(self, painter, w, h):
        pen = QPen(self.grid_color)
        pen.setWidth(1)
        painter.setPen(pen)
        if self.grid_type==GridType.SQUARE:
            for x in range(0,w,self.grid_size):
                painter.drawLine(x,0,x,h)
            for y in range(0,h,self.grid_size):
                painter.drawLine(0,y,w,y)
        else:
            step_y=self.grid_size*0.866
            rows=int(h/step_y)+2
            cols=int(w/self.grid_size)+2
            for r in range(rows):
                for c in range(cols):
                    x = c*self.grid_size + (r%2)*self.grid_size/2
                    y = r*step_y
                    x, y = int(x), int(y)
                    if c<cols-1:
                        painter.drawLine(x,y,x+self.grid_size,y)
                    if r<rows-1:
                        next_y = (r+1)*step_y
                        next_y = int(next_y)
                        painter.drawLine(x,y,x+self.grid_size//2, next_y)
                        painter.drawLine(x,y,x-self.grid_size//2, next_y)

    def drawTempMode(self, painter, w, h):
        polygons = []
        a = 60
        start_x = 200
        start_y = 200
        sqrt3 = math.sqrt(3)
        def get_square(x,y,a,rotate_angle=0,color=QColor(100,220,100)): 
            # 以左上顶点为中心进行旋转
            import numpy as np
            points = []
            cos = np.cos(np.radians(rotate_angle))
            sin = np.sin(np.radians(rotate_angle))
            points.append(QPointF(x,y))
            points.append(QPointF(x+a*cos, y-a*sin))
            points.append(QPointF(x+a*cos+a*sin, y - a*sin+a*cos))
            points.append(QPointF(x + a*sin, y + a*cos))
            return Polygon(points,color)
        def get_triangle(x,y,a,rotate_angle=0,color=QColor(100,100,220)):
            import numpy as np
            points = []
            theta = np.radians(rotate_angle)
            pi_div_6 = np.pi/6
            pi_div_3 = np.pi/3
            points.append(QPointF(x,y))
            points.append(QPointF(x + a*np.sin(theta-pi_div_6), y + a*np.cos(theta-pi_div_6)))
            points.append(QPointF(x + a*np.cos(pi_div_3-theta), y+ a*np.sin(pi_div_3-theta)))
            return Polygon(points,color)
        
        if self.temp_mode_type == TempModeType.V_99666:
            polygons.append(get_square(start_x, start_y, a, 0, QColor("#C86464")))
            polygons.append(get_square(start_x+a, start_y, a, 0, QColor("#C86464")))
            polygons.append(get_triangle(start_x+a/2, start_y - a*sqrt3/2, a, 0, QColor("#6496C8")))
            polygons.append(get_triangle(start_x+a/2, start_y - a*sqrt3/2, a, 60, QColor("#6496C8")))
            polygons.append(get_triangle(start_x+3*a/2, start_y - a*sqrt3/2, a, 0, QColor("#6496C8")))

        elif self.temp_mode_type == TempModeType.V_96966:
            polygons.append(get_square(start_x, start_y, a, 0, QColor("#C86464")))
            polygons.append(get_triangle(start_x + a, start_y, a, 30, QColor("#6496C8")))
            polygons.append(get_square(start_x + a, start_y, a, 60, QColor("#C86464")))
            polygons.append(get_triangle(start_x + a/2, start_y - a*sqrt3/2, a, 0, QColor("#6496C8")))
            polygons.append(get_triangle(start_x + a/2, start_y - a*sqrt3/2, a, 60, QColor("#6496C8")))

        elif self.temp_mode_type == TempModeType.F_99666_1:
            x = start_x
            y = start_y #f35b62
            for i in range(6):
                polygons.append(get_triangle(x, y, a, 0, QColor("#0356a4")))
                polygons.append(get_triangle(x-a/2, y + a*sqrt3/2+a, a, 60, QColor("#0356a4")))
                polygons.append(get_square(x - a/2, y + a*sqrt3/2, a, 0, QColor("#0356a4")))
                x += a
            x = start_x - a/2
            y = start_y + a*sqrt3/2 + a
            for i in range(7):
                color = QColor("#f35b62") if i==3 else QColor("#0356a4")
                polygons.append(get_triangle(x, y, a, 0, color))
                polygons.append(get_triangle(x-a/2, y + a*sqrt3/2+a, a, 60, color))
                polygons.append(get_square(x - a/2, y + a*sqrt3/2, a, 0, color))
                x += a
            x = start_x
            y = start_y + 2*(a*sqrt3/2 + a)
            for i in range(6):
                polygons.append(get_triangle(x, y, a, 0, QColor("#0356a4")))
                polygons.append(get_triangle(x-a/2, y + a*sqrt3/2+a, a, 60, QColor("#0356a4")))
                polygons.append(get_square(x - a/2, y + a*sqrt3/2, a, 0, QColor("#0356a4")))
                x += a
        elif self.temp_mode_type == TempModeType.F_99666_2:
            polygons.append(get_square(start_x + a, start_y + a, a, -30, QColor("#0356a4")))
            polygons.append(get_square(start_x + a * 2 + sqrt3/2*a, start_y + a*3/2, a, -30, QColor("#0356a4")))
            polygons.append(get_square(start_x + a/2, start_y + 2 * a + sqrt3/2*a, a, -30, QColor("#0356a4")))
            polygons.append(get_square(start_x + a * (3+sqrt3)/2, start_y + a * (5+sqrt3)/2, a, -30, QColor("#0356a4")))
            x = start_x
            y = start_y
            polygons.append(get_square(x, y, a, 0, QColor("#f35b62")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#f35b62")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#f35b62")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#f35b62")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#f35b62")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
        
            x = start_x - a/2
            y = start_y + a*sqrt3/2 + a
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))

            x = start_x - a
            y = start_y + 2 * (a*sqrt3/2 + a)
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))
            x += a + sqrt3*a/2
            y += a/2
            polygons.append(get_square(x, y, a, 0, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 120, QColor("#0356a4")))
            polygons.append(get_triangle(x, y, a, 330, QColor("#0356a4")))
            polygons.append(get_triangle(x + a, y, a, 30, QColor("#0356a4")))
            polygons.append(get_triangle(x, y+a, a, 60, QColor("#0356a4")))

            #polygons.append(get_triangle(start_x+3*a/2, start_y - a*sqrt3/2, a, 0, QColor("#6496C8")))

        self.polygons = polygons

        for poly in polygons:
            self.drawPolygon(painter, poly)

    def drawPolygon(self, painter, polygon):
        pen=QPen(polygon.color)
        pen.setWidth(2)
        painter.setPen(pen)
        brush_color=QColor(polygon.color)
        brush_color.setAlpha(150)
        painter.setBrush(QBrush(brush_color))
        if len(polygon.points)>2:
            painter.drawPolygon(*polygon.points)
        elif len(polygon.points)==2:
            painter.drawLine(polygon.points[0],polygon.points[1])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()

        if self.temp_mode:
            self.drawTempMode(painter, w, h)
            return

        # 网格
        self.drawGrid(painter,w,h)

        # 绘制多边形
        for poly in self.polygons:
            self.drawPolygon(painter, poly)

        # 当前折线
        if self.current_points:
            pen=QPen(self.current_color if self.current_color else QColor(0,0,0))
            pen.setWidth(2)
            painter.setPen(pen)
            for i in range(len(self.current_points)-1):
                painter.drawLine(self.current_points[i],self.current_points[i+1])
            pen=QPen(QColor(0,0,0,100))
            pen.setWidth(2)
            painter.setPen(pen)
            painter.drawEllipse(self.hover_point,5,5)

        # 高亮选中
        polys_to_highlight = [self.selected_polygon] if self.mode == Mode.SELECT_SINGLE else self.selected_polygons
        for poly in polys_to_highlight:
            if not poly: continue
            pen = QPen(QColor(255,0,0))
            pen.setWidth(2)
            painter.setPen(pen)
            # 半透明斜线填充
            brush = QBrush(Qt.Dense4Pattern)
            brush.setColor(QColor(255,0,0,50))
            painter.setBrush(brush)
            pts = poly.points
            if len(pts) > 2:
                painter.drawPolygon(*pts)
            elif len(pts) == 2:
                painter.drawLine(pts[0], pts[1])

        if self.mode == Mode.DRAW and self.current_points and self.preview_point:
            last_pt = self.current_points[-1]

            x1, y1 = last_pt.x(), last_pt.y()
            x2, y2 =  self.preview_point.x(), self.preview_point.y()
            # 转为int
            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)

            pen = QPen(QColor(0, 0, 0, 120), 2)   # 半透明黑色
            painter.setPen(pen)
            painter.drawLine(x1, y1, x2, y2)

        if self.mode == Mode.SELECT_MULTI and self.multi_select_rect_start and self.multi_select_rect_end:
            x1, y1 = self.multi_select_rect_start
            x2, y2 = self.multi_select_rect_end
            rect_left = min(x1, x2)
            rect_top = min(y1, y2)
            rect_width = abs(x2 - x1)
            rect_height = abs(y2 - y1)

            pen = QPen(QColor(0, 0, 255), 1, Qt.DashLine)  # 蓝色虚线
            brush = QBrush(QColor(0, 0, 255, 50))  # 半透明蓝色填充
            painter.setPen(pen)
            painter.setBrush(brush)
            painter.drawRect(rect_left, rect_top, rect_width, rect_height)

        painter.end()

    def renderToImage(self, rect, need_grid=True):
        """
        rect: QRect，代表你希望导出的区域（以 widget 像素坐标为准）
        返回值: QImage（背景透明）
        """

        # 创建透明背景的图像
        img = QImage(rect.width(), rect.height(), QImage.Format_ARGB32)
        img.fill(Qt.transparent)

        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)

        # 将 painter 的原点移到 rect 左上角（这样 paintEvent 逻辑可以复用）
        painter.translate(-rect.left(), -rect.top())

        # ===== 调用你的绘图逻辑 =====
        w,h=self.width(),self.height()
        if need_grid:
            self.drawGrid(painter, w, h)        # 你已有的画网格方法
        for poly in self.polygons:
            self.drawPolygon(painter, poly)  # 你已有的画多边形方法

        # 注意：不要绘制背景，不要绘制 UI，不要绘制选择框
        # 只绘制网格和图形

        painter.end()
        return img


    def keyPressEvent(self, event):
        # 方向键平移
        dx, dy = 0, 0
        step = self.grid_size if self.grid_type == GridType.SQUARE else self.grid_size * 0.866
        key = event.key()

        if event.modifiers() & Qt.ControlModifier:
            if key == Qt.Key_Z:
                self.undo()
                return
            if key == Qt.Key_Y:
                self.redo()
                return
            if key == Qt.Key_C:
                self.copy_selected_polygons()
                return
            if key == Qt.Key_S:
                self.save_shapes()
                return
            if key == Qt.Key_E:
                self.on_btn_export_shape_png()
                return

        if self.selected_polygon is not None:
            if key == Qt.Key_Left:
                dx = -step
            elif key == Qt.Key_Right:
                dx = step
            elif key == Qt.Key_Up:
                dy = -step
                if self.grid_type == GridType.TRIANGLE:
                    dx = -self.grid_size / 2 if (round((self.selected_polygon.points[0].y() / (self.grid_size * 0.866))) % 2 == 0) else self.grid_size / 2
            elif key == Qt.Key_Down:
                dy = step
                if self.grid_type == GridType.TRIANGLE:
                    dx = -self.grid_size / 2 if (round((self.selected_polygon.points[0].y() / (self.grid_size * 0.866))) % 2 == 0) else self.grid_size / 2
        if key == Qt.Key_Q:
            # 切换到绘制模式
            self.draw_radio.setChecked(True)
            self.change_mode(Mode.DRAW)
        elif key == Qt.Key_W:
            # 切换到单选模式
            self.select_radio.setChecked(True)
            self.change_mode(Mode.SELECT_SINGLE)
        elif key == Qt.Key_E:
            # 切换到多选模式
            self.select_multi_radio.setChecked(True)
            self.change_mode(Mode.SELECT_MULTI)
        elif key == Qt.Key_Delete or key == Qt.Key_Backspace:
            self.delete_selected()
        elif key == Qt.Key_Escape:
            # 取消当前操作
            if self.mode == Mode.DRAW:
                self.current_points = []
                self.update()
            elif self.mode in [Mode.SELECT_SINGLE, Mode.SELECT_MULTI]:
                self.selected_polygon = None
                self.selected_polygons = []
                self.update()

        else:
            super().keyPressEvent(event)
            return

        # 单选模式移动单个多边形
        if self.mode == Mode.SELECT_SINGLE and self.selected_polygon:
            self.selected_polygon.move(dx, dy, self.grid_size, self.grid_type)
        # 多选模式移动选中列表
        elif self.mode == Mode.SELECT_MULTI and self.selected_polygons:
            for poly in self.selected_polygons:
                poly.move(dx, dy, self.grid_size, self.grid_type)

        self.update()

    def save_shapes(self):
        """
        保存当前多边形列表到文件。
        格式：每行一个多边形，颜色十六进制，后跟顶点坐标列表。
        例：#ff0000 0,0 40,0 40,40 0,40
        """
        postfix = "cta" if self.grid_type==GridType.TRIANGLE else "csq"
        filename = QFileDialog.getSaveFileName(self, "保存", "", f"文本文件 (*.{postfix})")[0]
        if filename:
            with open(filename, 'w') as f:
                for poly in self.polygons:
                    color_str = poly.color.name()
                    points_str = ' '.join(f"{int(p.x())},{int(p.y())}" for p in poly.points)
                    f.write(f"{color_str} {points_str}\n") 


    def load_shapes(self):
        """
        从文件加载多边形列表。
        文件格式同 save_shapes 方法。
        """
        filename = QFileDialog.getOpenFileName(self, "加载", "", "文本文件 (*.csq *.cta)")[0]
        if not filename:
            return
        if filename.endswith('.csq'):
            self.grid_type = GridType.SQUARE
            self.grid_selector.setCurrentIndex(0)
        elif filename.endswith('.cta'):
            self.grid_type = GridType.TRIANGLE
            self.grid_selector.setCurrentIndex(1)
        self.polygons = []
        with open(filename, 'r') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 2:
                    continue
                color_str = parts[0]
                points = []
                for pt_str in parts[1:]:
                    x_str, y_str = pt_str.split(',')
                    points.append(QPointF(float(x_str), float(y_str)))
                color = QColor(color_str)
                poly = Polygon(points, color)
                self.polygons.append(poly)
        self.update()

    def choose_custom_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.set_selected_color(color)

    def select_by_list(self):
        # 弹出窗口，包含一个多选列表，列出所有多边形的索引和颜色
        window = QDialog(self)
        window.setWindowTitle("通过列表选择多边形")
        window.setGeometry(150, 150, 300, 400)
        
        from PyQt5.QtWidgets import QListWidget, QVBoxLayout, QPushButton, QListWidgetItem
        layout = QVBoxLayout()
        list_widget = QListWidget()
        for i, poly in enumerate(self.polygons):
            edge_count = len(poly.points)
            polygon_name = f"多边形 {i} - 边数 {edge_count}"
            list_item = QListWidgetItem(polygon_name)
            list_item.setForeground(poly.color)
            list_widget.addItem(list_item)
        list_widget.setSelectionMode(QListWidget.MultiSelection)
        layout.addWidget(list_widget)
        ok_button = QPushButton("确定")
        layout.addWidget(ok_button)
        window.setLayout(layout)

        # 更新列表选择状态时，更新 selected_polygon或 selected_polygons
        def on_item_changed():
            selected_items = list_widget.selectedItems()
            if len(selected_items) == 1:
                # 切换到单选模式
                self.mode = Mode.SELECT_SINGLE
                self.select_radio.setChecked(True)
                text = selected_items[0].text()
                index = int(text.split()[1])
                if 0 <= index < len(self.polygons):
                    self.selected_polygon = self.polygons[index]
                    self.selected_polygons = []
            else:
                # 切换到多选模式
                self.mode = Mode.SELECT_MULTI
                self.select_multi_radio.setChecked(True)
                self.selected_polygons = []
                for item in selected_items:
                    text = item.text()
                    index = int(text.split()[1])
                    if 0 <= index < len(self.polygons):
                        self.selected_polygons.append(self.polygons[index])
                self.selected_polygon = None
            self.update()
        list_widget.itemSelectionChanged.connect(on_item_changed)


        def on_ok():
            selected_items = list_widget.selectedItems()
            self.selected_polygons = []
            for item in selected_items:
                text = item.text()
                index = int(text.split()[1])
                if 0 <= index < len(self.polygons):
                    self.selected_polygons.append(self.polygons[index])
            window.accept()
            self.update()
        ok_button.clicked.connect(on_ok)
        window.exec_()

    def set_background_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            palette = self.palette()
            palette.setColor(self.backgroundRole(), color)
            self.setPalette(palette)

    def set_grid_color(self):
        color = QColorDialog.getColor()
        if color.isValid():
            self.grid_color = color
            self.update()


# -------------------- 运行 --------------------
if __name__=="__main__":
    app=QApplication(sys.argv)
    win=Canvas()
    win.show()
    sys.exit(app.exec_())
