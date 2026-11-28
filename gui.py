from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)


def ask_paths(default_inputs, default_output):
    """Show a window. Returns (list_of_input_folders, output_folder) or None if cancelled.

    Needs a QApplication (e.g. QgsApplication with GUI enabled) to exist already.
    """
    result = {"value": None}

    window = QDialog()
    window.setWindowTitle("Distress layers")
    layout = QVBoxLayout(window)

    layout.addWidget(QLabel("Season folders to process:"))
    listbox = QListWidget()
    listbox.setSelectionMode(QAbstractItemView.ExtendedSelection)
    listbox.setMinimumWidth(600)
    listbox.addItems(default_inputs)
    layout.addWidget(listbox)

    def add_input():
        path = QFileDialog.getExistingDirectory(window, "Select a season folder")
        if path:
            listbox.addItem(path)

    def remove_input():
        for item in listbox.selectedItems():
            listbox.takeItem(listbox.row(item))

    button_row = QHBoxLayout()
    add_button = QPushButton("Add folder")
    add_button.clicked.connect(add_input)
    button_row.addWidget(add_button)
    remove_button = QPushButton("Remove selected")
    remove_button.clicked.connect(remove_input)
    button_row.addWidget(remove_button)
    button_row.addStretch()
    layout.addLayout(button_row)

    layout.addWidget(QLabel("Output folder:"))
    output_row = QHBoxLayout()
    output_edit = QLineEdit(default_output)
    output_row.addWidget(output_edit)

    def choose_output():
        path = QFileDialog.getExistingDirectory(window, "Select output folder", output_edit.text())
        if path:
            output_edit.setText(path)

    browse_button = QPushButton("Browse")
    browse_button.clicked.connect(choose_output)
    output_row.addWidget(browse_button)
    layout.addLayout(output_row)

    def run():
        inputs = [listbox.item(i).text() for i in range(listbox.count())]
        if len(inputs) == 0:
            return
        result["value"] = (inputs, output_edit.text())
        window.accept()

    run_button = QPushButton("Run")
    run_button.clicked.connect(run)
    layout.addWidget(run_button)

    window.exec_()
    return result["value"]
