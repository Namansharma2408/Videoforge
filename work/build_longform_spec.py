"""Build the NumPy long-form (13 minute) VideoForge spec.

The source package `numpy_13_minute_youtube_package/numpy_13_minute_longform.json`
is a content manifest, not a renderable spec: it has no templates, no content
payloads and no engine metadata. This script converts it into a spec the
engine can render:

  * every source section becomes one or more scenes with a `code_walkthrough`
    template, the real source code and the printed result beside it;
  * the narration keeps the wording and order of the supplied script, with
    digits spelled out for speech and sentences kept short enough for the
    caption gate;
  * the sections are expanded so the finished video really runs about
    thirteen minutes instead of the seven minutes the bare script gives.

Run:  python work/build_longform_spec.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "numpy_13_minute_youtube_package" / "numpy_13_minute_longform.json"
OUT = ROOT / "work" / "specs" / "numpy_longform_13min.json"

THEME = {
    "preset": "dark_code",
    "overrides": {
        "bg_1": "#09090D",
        "bg_2": "#14141B",
        "bg_3": "#34343C",
        "text_primary": "#FAF4F6",
        "text_secondary": "#B9B9C4",
        "accent_1": "#E20D35",
        "accent_2": "#FF4160",
        "accent_3": "#FFFFFF",
        "accent_4": "#B3132B",
        "success": "#43D17A",
        "error": "#FF4D5A",
        "highlight": "#FF293F",
        "code_bg": "#111116",
        "code_text": "#F7F7FA",
    },
}

# ----------------------------------------------------------------------
# Scene payloads. `code` is shown on the left, `output` on the right.
# ----------------------------------------------------------------------
SCENES: list[dict] = [
    # ---------------- Chapter 1: loop versus NumPy --------------------
    {
        "id": "s01_one_million_numbers",
        "chapter": "Loop vs NumPy speed test",
        "template": "code_walkthrough",
        "title": "One million numbers",
        "filename": "speed_test.py",
        "language": "python",
        "code": [
            "import numpy as np",
            "",
            "py_list = list(range(1_000_000))",
            "np_arr = np.arange(1_000_000)",
        ],
        "output": [
            "# a Python list and a NumPy array",
            "# now hold the same one million values",
        ],
        "narration": (
            "Here is a list of one million numbers. I want to double every one of them. "
            "The normal Python way is a list comprehension. The NumPy way is to multiply the whole array by two. "
            "Both versions hold the same one million values. Only the way we ask for the work changes."
        ),
    },
    {
        "id": "s02_benchmark_both",
        "chapter": "Loop vs NumPy speed test",
        "template": "code_walkthrough",
        "title": "Time both versions",
        "filename": "speed_test.py",
        "language": "notebook",
        "code": [
            "%timeit [x * 2 for x in py_list]",
            "%timeit np_arr * 2",
        ],
        "output": [
            "Python list : about 30 ms",
            "NumPy array : about 0.7 ms",
            "(your numbers will differ)",
        ],
        "narration": (
            "Now we time both versions in the notebook. The first line runs the Python list again and again. "
            "The second line multiplies the NumPy array again and again. "
            "On my machine the Python version takes about thirty milliseconds. The NumPy version takes less than one. "
            "That is roughly forty times faster, and the code is shorter too. "
            "Your own numbers will differ, because every computer has its own speed. "
            "The gap between the two lines is what really matters."
        ),
    },
    {
        "id": "s03_what_is_numpy",
        "chapter": "What NumPy is and why it matters",
        "template": "code_walkthrough",
        "title": "The array is the core idea",
        "filename": "why_numpy.py",
        "language": "python",
        "code": [
            "import numpy as np",
            "",
            "values = np.array([1.5, 2.5, 3.5])",
            "print(values * 2)",
        ],
        "output": [
            "[3. 5. 7.]",
        ],
        "narration": (
            "In the next thirteen minutes you will learn how this works. NumPy stands for Numerical Python. "
            "Its core is one object: the array, called an ndarray. "
            "A paper from twenty twenty, written by the NumPy team, calls it the base of the scientific Python world. "
            "The libraries you will learn next, like pandas, Matplotlib and scikit-learn, are built on it. "
            "That paper also says NumPy was used to detect gravitational waves and to take the first black hole picture."
        ),
    },
    {
        "id": "s04_why_it_is_fast",
        "chapter": "What NumPy is and why it matters",
        "template": "code_walkthrough",
        "title": "Why arrays are fast",
        "filename": "why_numpy.py",
        "language": "python",
        "code": [
            "# a Python list can hold anything",
            "mixed = [1, 'two', [3.0], {'four': 4}]",
            "",
            "# a NumPy array holds one data type",
            "typed = np.array([1, 2, 3, 4])",
        ],
        "output": [
            "list : mixed types, boxed values",
            "array: one type, one memory block",
        ],
        "narration": (
            "Why is it fast? A Python list can hold anything: numbers, text, other lists. "
            "Each value sits in its own little box, so the computer must chase pointers. "
            "A NumPy array holds one data type, and every value sits together in one block of memory. "
            "The work then happens in compiled code, not in the Python interpreter. "
            "Working on whole arrays at once is called vectorization. That is the main idea of this video."
        ),
    },
    # ---------------- Chapter 2: setup and import ---------------------
    {
        "id": "s05_setup_install",
        "chapter": "Setup and import",
        "template": "code_walkthrough",
        "title": "Install NumPy",
        "filename": "setup.sh",
        "language": "bash",
        "code": [
            "python -m pip install numpy",
        ],
        "output": [
            "Successfully installed numpy-x.y.z",
            "(Colab users can skip this step)",
        ],
        "narration": (
            "Before we write any code, we need NumPy on the machine. If you use Google Colab, NumPy is already installed for you. "
            "On your own computer, open a terminal and run the command on screen. "
            "The first line asks Python to install the package. The last line confirms the install worked. "
            "We test it with a tiny array, so you can see the output before we move on."
        ),
    },
    {
        "id": "s06_import_and_version",
        "chapter": "Setup and import",
        "template": "code_walkthrough",
        "title": "Import and check the version",
        "filename": "setup.py",
        "language": "python",
        "code": [
            "import numpy as np",
            "print(np.__version__)",
        ],
        "output": [
            "2.5.4",
        ],
        "narration": (
            "Now import it as np. This alias is the universal convention, so you will see it in almost every NumPy project. "
            "We also check our version. Any version that starts with a two works for this video. "
            "The machine used here had version two point five point four. "
            "If you are on a very old setup, the guide at numpy dot org lists the supported Python versions."
        ),
    },
    # ---------------- Chapter 3: creating arrays ----------------------
    {
        "id": "s07_array_from_list",
        "chapter": "Creating arrays",
        "template": "code_walkthrough",
        "title": "Make an array from a list",
        "filename": "arrays.py",
        "language": "python",
        "code": [
            "numbers = np.array([10, 20, 30, 40])",
            "print(numbers)",
            "print(numbers.dtype)",
        ],
        "output": [
            "[10 20 30 40]",
            "int64",
        ],
        "narration": (
            "The simplest way to make an array is from a Python list. We wrap the list in the array function, and NumPy gives us a new object. "
            "Print it and you see the values, with no commas between them. "
            "Every array has a data type, called dtype. Here it is a sixty-four bit integer, because all four values are whole numbers. "
            "An array with a decimal in it shows the float type instead."
        ),
    },
    {
        "id": "s08_two_dimensional_array",
        "chapter": "Creating arrays",
        "template": "code_walkthrough",
        "title": "Rows, columns, shape and size",
        "filename": "arrays.py",
        "language": "python",
        "code": [
            "matrix = np.array([[1, 2, 3],",
            "                   [4, 5, 6]])",
            "print(matrix.ndim)",
            "print(matrix.shape)",
            "print(matrix.size)",
        ],
        "output": [
            "2",
            "(2, 3)",
            "6",
        ],
        "narration": (
            "Now a two-dimensional array, which is rows and columns. The name ndim tells you how many dimensions it has. "
            "This one has two. The shape tells you the rows and the columns: two rows of three. "
            "The size tells you how many values live in total, and here it is six. "
            "Shape is the property you will check most often."
        ),
    },
    {
        "id": "s09_builtin_creators",
        "chapter": "Creating arrays",
        "template": "code_walkthrough",
        "title": "Built-in array creators",
        "filename": "arrays.py",
        "language": "python",
        "code": [
            "print(np.zeros((2, 3)))",
            "print(np.ones(3))",
            "print(np.arange(0, 10, 2))",
            "print(np.linspace(0, 1, 5))",
        ],
        "output": [
            "[[0. 0. 0.]",
            " [0. 0. 0.]]",
            "[1. 1. 1.]",
            "[0 2 4 6 8]",
            "[0.   0.25 0.5  0.75 1.  ]",
        ],
        "narration": (
            "Typing every value is not practical, so NumPy has built-in creators. Zeros makes an array full of zeros. "
            "Ones makes one full of ones. You give zeros the shape you want, and ones a single length. "
            "Arange works like the range function in Python. It takes a start, a stop and a step, and the stop value is left out. "
            "Linspace gives you a fixed number of even steps, and it includes both end points."
        ),
    },
    {
        "id": "s10_reshape_and_dtype",
        "chapter": "Creating arrays",
        "template": "code_walkthrough",
        "title": "Reshape and change the type",
        "filename": "arrays.py",
        "language": "python",
        "code": [
            "print(np.arange(12).reshape(3, 4))",
            "print(np.array([1, 2, 3.5]).dtype)",
            "print(np.array([1, 2, 3]).astype(float))",
        ],
        "output": [
            "[[ 0  1  2  3]",
            " [ 4  5  6  7]",
            " [ 8  9 10 11]]",
            "float64",
            "[1. 2. 3.]",
        ],
        "narration": (
            "Finally, reshape changes the layout without changing the data. "
            "One rule: the new shape must hold exactly the same number of elements. Twelve elements fit three by four, as you can see. "
            "One more detail matters for your data. If you mix integers and decimals, NumPy upgrades the whole array to one type. "
            "When you want to force a type, the astype method does the work for you."
        ),
    },
    # ---------------- Chapter 4: indexing and slicing -----------------
    {
        "id": "s11_indexing_one_dimension",
        "chapter": "Indexing and slicing",
        "template": "code_walkthrough",
        "title": "Indexing and slicing a row",
        "filename": "indexing.py",
        "language": "python",
        "code": [
            "x = np.array([10, 20, 30, 40, 50])",
            "print(x[0])",
            "print(x[2])",
            "print(x[-1])",
            "print(x[1:4])",
            "print(x[::2])",
        ],
        "output": [
            "10",
            "30",
            "50",
            "[20 30 40]",
            "[10 30 50]",
        ],
        "narration": (
            "Indexing starts at zero, just like Python lists. So the first value sits at index zero, and the third value sits at index two. "
            "Negative numbers count from the end, so minus one gives the last value. "
            "A colon means a range. The start value is included, and the stop value is left out. "
            "A second colon adds a step, so you can take every second value in one short line."
        ),
    },
    {
        "id": "s12_indexing_two_dimensions",
        "chapter": "Indexing and slicing",
        "template": "code_walkthrough",
        "title": "Indexing a matrix",
        "filename": "indexing.py",
        "language": "python",
        "code": [
            "m = np.arange(1, 13).reshape(3, 4)",
            "print(m[0, 1])",
            "print(m[:, 1])",
            "print(m[1, :])",
            "print(m[0:2, 1:3])",
        ],
        "output": [
            "2",
            "[ 2  6 10]",
            "[5 6 7 8]",
            "[[2 3]",
            " [6 7]]",
        ],
        "narration": (
            "For two dimensions, you give the row and the column, separated by a comma. "
            "The first line builds a matrix with three rows and four columns. "
            "Then we pick one value, one whole column, and one whole row. "
            "A colon on its own means everything along that axis. "
            "The last line takes two rows and two columns at the same time. That trick is very common with tables."
        ),
    },
    {
        "id": "s13_view_versus_copy",
        "chapter": "Indexing and slicing",
        "template": "code_walkthrough",
        "title": "A slice is a view",
        "filename": "indexing.py",
        "language": "python",
        "code": [
            "v = x[1:4]",
            "v[0] = 999",
            "print(x)",
        ],
        "output": [
            "[ 10 999  30  40  50]",
        ],
        "narration": (
            "Now an important gotcha that trips up most beginners. A slice is not a copy. It is a view of the same data. "
            "So changing the slice changes the original array. "
            "We took a slice, we changed the first value in it, and the original now shows the new value too. "
            "If you want an independent copy, call the copy method."
        ),
    },
    {
        "id": "s14_copy_keeps_data_safe",
        "chapter": "Indexing and slicing",
        "template": "code_walkthrough",
        "title": "Use copy when you need independence",
        "filename": "indexing.py",
        "language": "python",
        "code": [
            "x = np.array([10, 20, 30, 40, 50])",
            "c = x[1:4].copy()",
            "c[0] = 999",
            "print(x)",
        ],
        "output": [
            "[10 20 30 40 50]",
        ],
        "narration": (
            "Here is the safe version. We slice the array and we ask for a copy straight away. "
            "Now we change the first value of the copy. The print at the end shows the original array, and every value is untouched. "
            "A good habit is to copy whenever you plan to change a slice. "
            "It costs a little memory and it saves you a very confusing bug."
        ),
    },
    # ---------------- Chapter 5: vectorization and broadcasting -------
    {
        "id": "s15_vectorized_temperatures",
        "chapter": "Vectorization and broadcasting",
        "template": "code_walkthrough",
        "title": "Vectorization in action",
        "filename": "vectorize.py",
        "language": "python",
        "code": [
            "celsius = np.array([0, 25, 37, 100])",
            "print(celsius * 9 / 5 + 32)",
        ],
        "output": [
            "[ 32.   77.   98.6 212. ]",
        ],
        "narration": (
            "Here is vectorization in action. We convert temperatures from Celsius to Fahrenheit for a whole array, with no loop. "
            "Freezing point, room temperature, body temperature, boiling point. All four are converted in one line. "
            "Compare that with the Python version. You would write a loop, build a new list, and append one value at a time. "
            "The NumPy version is shorter, and it runs in compiled code."
        ),
    },
    {
        "id": "s16_element_wise_operations",
        "chapter": "Vectorization and broadcasting",
        "template": "code_walkthrough",
        "title": "Element by element",
        "filename": "vectorize.py",
        "language": "python",
        "code": [
            "a = np.array([1, 2, 3])",
            "b = np.array([10, 20, 30])",
            "print(a + b)",
            "print(a * b)",
            "print(a ** 2)",
        ],
        "output": [
            "[11 22 33]",
            "[10 40 90]",
            "[1 4 9]",
        ],
        "narration": (
            "Operations between two arrays of the same shape happen element by element. "
            "The first value of a is added to the first value of b. Then the second value is added to the second value, and so on. "
            "Notice that a times b is element-wise multiplication, not matrix multiplication. "
            "We compare those two ideas in the wrap-up. The last line squares every value."
        ),
    },
    {
        "id": "s17_broadcasting_rules",
        "chapter": "Vectorization and broadcasting",
        "template": "code_walkthrough",
        "title": "Broadcasting a row",
        "filename": "broadcast.py",
        "language": "python",
        "code": [
            "matrix = np.array([[1, 2, 3],",
            "                   [4, 5, 6]])",
            "vals = np.array([10, 20, 30])",
            "print(matrix + vals)",
        ],
        "output": [
            "[[11 22 33]",
            " [14 25 36]]",
        ],
        "narration": (
            "Now broadcasting. What if the shapes are different? NumPy stretches the smaller array to fit, as long as the shapes are compatible. "
            "The row of three values was applied to both rows of the matrix. The rule is easy to remember. "
            "NumPy compares the shapes from the right-hand side. Two dimensions fit if they are equal, or if one of them is one. "
            "Here the shapes are two by three and three, so they match."
        ),
    },
    {
        "id": "s18_broadcasting_error",
        "chapter": "Vectorization and broadcasting",
        "template": "code_walkthrough",
        "title": "When shapes do not fit",
        "filename": "broadcast.py",
        "language": "python",
        "code": [
            "np.array([1, 2, 3]) + np.array([1, 2])",
        ],
        "output": [
            "ValueError: operands could not be",
            "broadcast together with shapes (3,) (2,)",
        ],
        "narration": (
            "And if the shapes are not compatible, NumPy tells you. This cell is a deliberate mistake, so run it on its own. "
            "Three values cannot be added to two values. Neither shape can be stretched to match the other. "
            "The error message even shows you both shapes. That message is a useful clue when you work with real data. "
            "The fix is almost always to reshape one of the two arrays."
        ),
    },
    # ---------------- Chapter 6: boolean masking ----------------------
    {
        "id": "s19_boolean_mask",
        "chapter": "Boolean masking",
        "template": "code_walkthrough",
        "title": "Filter with a condition",
        "filename": "masking.py",
        "language": "python",
        "code": [
            "scores = np.array([35, 80, 45, 90, 60])",
            "print(scores > 50)",
            "print(scores[scores > 50])",
        ],
        "output": [
            "[False  True False  True  True]",
            "[80 90 60]",
        ],
        "narration": (
            "Boolean masking lets you filter data with a condition. Here are five test scores. "
            "The comparison creates an array of true and false values. That array is called a mask. "
            "Each mask value sits under the score it describes. "
            "Putting the mask inside the square brackets keeps only the true positions. "
            "The result is a new array with the three scores that passed. This is the tool you will use most often."
        ),
    },
    {
        "id": "s20_combining_conditions",
        "chapter": "Boolean masking",
        "template": "code_walkthrough",
        "title": "Combine two conditions",
        "filename": "masking.py",
        "language": "python",
        "code": [
            "print(scores[(scores >= 50) & (scores <= 80)])",
        ],
        "output": [
            "[80 60]",
        ],
        "narration": (
            "To combine conditions, use the ampersand for and, and the vertical bar for or. Put each condition in parentheses. "
            "The ampersand binds tighter than a comparison. "
            "This is the number one beginner error: using the Python keyword and. "
            "Python's and cannot compare whole arrays, so it raises an error. "
            "Use the ampersand with parentheses, and the same code works on one value or on a million."
        ),
    },
    {
        "id": "s21_count_matches",
        "chapter": "Boolean masking",
        "template": "code_walkthrough",
        "title": "Count and share the result",
        "filename": "masking.py",
        "language": "python",
        "code": [
            "print((scores > 50).sum())",
            "print((scores > 50).mean())",
        ],
        "output": [
            "3",
            "0.6",
        ],
        "narration": (
            "A bonus trick: true counts as one and false counts as zero. So a mask can be summed and averaged like any other array. "
            "The first line counts how many scores passed, and the answer is three. "
            "The second line gives the share of scores that passed, which is six tenths. "
            "The same trick gives you the share of missing values in a data set."
        ),
    },
    # ---------------- Chapter 7: aggregations and axis ----------------
    {
        "id": "s22_basic_aggregations",
        "chapter": "Aggregations and axis",
        "template": "code_walkthrough",
        "title": "The statistics you need",
        "filename": "stats.py",
        "language": "python",
        "code": [
            "n = np.array([10, 20, 30, 40, 50])",
            "print(np.sum(n))",
            "print(np.mean(n))",
            "print(n.min(), n.max())",
            "print(np.std(n))",
        ],
        "output": [
            "150",
            "30.0",
            "10 50",
            "14.142135623730951",
        ],
        "narration": (
            "NumPy includes the statistics functions you need, right in the array methods. The sum adds every value. "
            "The mean divides that total by the number of values. "
            "The min and max methods find the smallest and largest values. "
            "The standard deviation tells you how spread out the numbers are. "
            "You will use all of these on the real data set later. The same functions work on a matrix."
        ),
    },
    {
        "id": "s23_axis_argument",
        "chapter": "Aggregations and axis",
        "template": "code_walkthrough",
        "title": "The axis argument",
        "filename": "stats.py",
        "language": "python",
        "code": [
            "matrix = np.array([[1, 2, 3],",
            "                   [4, 5, 6]])",
            "print(matrix.sum(axis=0))",
            "print(matrix.sum(axis=1))",
            "print(matrix.mean(axis=0))",
        ],
        "output": [
            "[5 7 9]",
            "[ 6 15]",
            "[2.5 3.5 4.5]",
        ],
        "narration": (
            "With two-dimensional data, the axis argument decides the direction. Here is the way to remember it. "
            "The axis you name is the one that disappears. "
            "Axis zero collapses the rows, so you get one result per column: one plus four, two plus five, three plus six. "
            "Axis one collapses the columns, so you get one result per row. That habit is enough to read any axis argument."
        ),
    },
    # ---------------- Chapter 8: the Iris project --------------------
    {
        "id": "s24_load_the_iris_data",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Load the Iris dataset",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "from sklearn.datasets import load_iris",
            "",
            "iris = load_iris()",
            "X = iris.data",
            "y = iris.target",
            "",
            "print(X.shape, y.shape)",
            "print(iris.target_names)",
        ],
        "output": [
            "(150, 4) (150,)",
            "['setosa' 'versicolor' 'virginica']",
        ],
        "narration": (
            "Time to use everything on real data. This is the Iris dataset: measurements of one hundred and fifty iris flowers. "
            "There are fifty flowers from each of three species. "
            "The botanist Edgar Anderson collected the measurements. The statistician Ronald Fisher published them in nineteen thirty-six. "
            "It is one of the most famous data sets in science, and it ships with scikit-learn. So you can load it in one line. "
            "We have one hundred and fifty rows and four columns. Each row is a flower, and each column is one measurement."
        ),
    },
    {
        "id": "s25_feature_names_and_rows",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Know your columns",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "print(iris.feature_names)",
            "print(X[:5])",
        ],
        "output": [
            "['sepal length (cm)',",
            " 'sepal width (cm)',",
            " 'petal length (cm)',",
            " 'petal width (cm)']",
            "[[5.1 3.5 1.4 0.2]",
            " [4.9 3.  1.4 0.2]",
            " [4.7 3.2 1.3 0.2]",
            " [4.6 3.1 1.5 0.2]",
            " [5.  3.6 1.4 0.2]]",
        ],
        "narration": (
            "Before we do any maths, let us look at the data. "
            "The feature names give the order of the columns: sepal length, sepal width, petal length and petal width. "
            "All of them are in centimetres. The first five rows show real measurements. "
            "A flower with long thin petals looks different from one with short fat petals. "
            "That difference is what we are about to measure. Shape and indexing work here just as they did before."
        ),
    },
    {
        "id": "s26_summary_of_each_column",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Summarise each column",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "print(np.round(X.mean(axis=0), 2))",
            "print(X.min(axis=0))",
            "print(X.max(axis=0))",
        ],
        "output": [
            "[5.84 3.06 3.76 1.2 ]",
            "[4.3 2.  1.  0.1]",
            "[7.9 4.4 6.9 2.5]",
        ],
        "narration": (
            "Let us summarise each measurement column. The mean along axis zero gives the average flower. "
            "Its sepal length is five point eight four centimetres. Its petal length is three point seven six centimetres. "
            "The minimum and maximum lines show how wide each column spreads. "
            "Petal length runs from one centimetre to six point nine. Sepal width only moves between two and four point four."
        ),
    },
    {
        "id": "s27_species_averages",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Compare the three species",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "for k, name in enumerate(iris.target_names):",
            "    avg = np.round(X[y == k].mean(axis=0), 2)",
            "    print(name, avg)",
        ],
        "output": [
            "setosa [5.01 3.43 1.46 0.25]",
            "versicolor [5.94 2.77 4.26 1.33]",
            "virginica [6.59 2.97 5.55 2.03]",
        ],
        "narration": (
            "The species averages reveal a clear pattern. We use Boolean masking inside a small loop, so each line works on one species only. "
            "Petal length is one point four six centimetres for setosa. "
            "It is four point two six for versicolor, and five point five five for virginica. "
            "Virginica petals are about three point eight times longer than setosa petals."
        ),
    },
    {
        "id": "s28_separation_and_extremes",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Does petal length separate them?",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "petal_len = X[:, 2]",
            "print(petal_len[y == 0].max())",
            "print(petal_len[y == 1].min())",
            "",
            "i = np.argmax(petal_len)",
            "print(i, iris.target_names[y[i]])",
            "print((X[:, 0] > 7).sum())",
        ],
        "output": [
            "1.9",
            "3.0",
            "118 [7.7 2.6 6.9 2.3] virginica",
            "12",
        ],
        "narration": (
            "The longest setosa petal is one point nine centimetres. The shortest versicolor petal is three point zero centimetres. "
            "So petal length alone perfectly separates setosa from the other two species. "
            "That is a real finding, from a few lines of NumPy. "
            "We can also find the flower with the longest petal. "
            "And we can count the flowers with sepals longer than seven centimetres."
        ),
    },
    {
        "id": "s29_standardisation",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Standardise every column",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "Z = (X - X.mean(axis=0)) / X.std(axis=0)",
            "print(np.allclose(Z.mean(axis=0), 0))",
            "print(Z.std(axis=0))",
        ],
        "output": [
            "True",
            "[1. 1. 1. 1.]",
        ],
        "narration": (
            "Finally, here is broadcasting at work on real data. We subtract each feature's mean and divide by its standard deviation. "
            "The mean of each column is a vector of four numbers. NumPy broadcasts that vector across every row of the data. "
            "Now every column has mean zero and standard deviation one. "
            "This step is called standardization, and it is used constantly in machine learning. "
            "It stops one big measurement from dominating a model."
        ),
    },
    {
        "id": "s30_correlations",
        "chapter": "Real-data project: the Iris dataset",
        "template": "code_walkthrough",
        "title": "Measure the relationships",
        "filename": "iris_project.py",
        "language": "python",
        "code": [
            "print(np.round(np.corrcoef(X[:, 2], X[:, 3])[0, 1], 2))",
            "print(np.round(np.corrcoef(X[:, 0], X[:, 1])[0, 1], 2))",
        ],
        "output": [
            "0.96",
            "-0.12",
        ],
        "narration": (
            "We can also calculate correlations. Petal length and petal width have a correlation of zero point nine six. "
            "Those two measurements move together. "
            "Sepal length and sepal width have a correlation of about minus zero point one two. So they are almost unrelated. "
            "In under three minutes we used shapes, slicing, masks, axes and broadcasting on a real scientific data set."
        ),
    },
    # ---------------- Chapter 9: mistakes and what comes next ----------
    {
        "id": "s31_four_common_mistakes",
        "chapter": "Common mistakes, what next, wrap-up",
        "template": "recap",
        "title": "Four mistakes to avoid",
        "points": [
            {"text": "Slices are views, so call copy when you need independence."},
            {"text": "Combine conditions with ampersand and vertical bar, never and and or."},
            {"text": "For axes, the axis you name is the one that disappears."},
            {"text": "Check shape first whenever something does not broadcast."},
        ],
        "narration": (
            "Quick recap of the four mistakes that trip up most beginners. "
            "One: slices are views, so use copy when you need independence. "
            "Two: combine conditions with the ampersand and the vertical bar in parentheses. Never use the Python keywords. "
            "Three: for axes, the axis you name is the one that disappears. "
            "Four: check shape first whenever something does not broadcast."
        ),
    },
    {
        "id": "s32_what_next_and_wrap_up",
        "chapter": "Common mistakes, what next, wrap-up",
        "template": "code_walkthrough",
        "title": "Where to go next",
        "filename": "next_steps.py",
        "language": "python",
        "code": [
            "rng = np.random.default_rng(seed=42)",
            "print(rng.integers(1, 100, size=5))",
            "",
            "A = np.array([[1, 2], [3, 4]])",
            "B = np.array([[5, 6], [7, 8]])",
            "print(A @ B)",
            "print(A * B)",
        ],
        "output": [
            "[ 9 77 65 44 43]",
            "[[19 22]",
            " [43 50]]",
            "[[ 5 12]",
            " [21 32]]",
        ],
        "narration": (
            "Where next? NumPy has a modern random number generator, called the default random generator. "
            "It gives the same numbers every time you ask for them. "
            "NumPy also has matrix multiplication with the at operator. "
            "It also has a full linear algebra module for solving equations. "
            "Then move on to pandas for tables and Matplotlib for charts. Both are built on what you just learned. "
            "Every line of code in this video is on screen, so you can type it along with me. "
            "If this helped, subscribe, and tell me which library you want next. Thanks for watching."
        ),
    },
]


def build() -> dict:
    scenes = []
    for payload in SCENES:
        scene = {
            "id": payload["id"],
            "template": payload.get("template", "code_walkthrough"),
            "chapter": payload.get("chapter"),
            "narration": payload["narration"],
            "content": {},
        }
        if scene["template"] == "code_walkthrough":
            scene["content"] = {
                "title": payload["title"],
                "filename": payload["filename"],
                "language": payload["language"],
                "code": payload["code"],
                "output": payload["output"],
            }
        else:
            scene["content"] = {
                "title": payload["title"],
                "points": payload["points"],
            }
        scenes.append(scene)

    spec = {
        "spec_version": "1.0",
        "meta": {
            "title": "NumPy in 13 Minutes: Beginner Crash Course (with Real Data)",
            "slug": "numpy_in_13_minutes",
            "subject": "coding",
            "level": "beginner",
            "language": "en",
            "video_type": "long_form_tutorial",
            "description": (
                "Learn NumPy from the ground up in this beginner-friendly Python tutorial. "
                "Vectorization, indexing, slicing, broadcasting, Boolean masking, statistics "
                "and a real Iris dataset project."
            ),
            "tags": [
                "NumPy", "Python", "NumPy tutorial", "Data science",
                "Python for beginners", "Tutorial", "Machine learning",
            ],
            "target_minutes": 13,
        },
        "output": {
            "resolution": "1920x1080",
            "fps": 30,
            "formats": ["mp4", "srt", "vtt", "thumbnail", "chapters"],
            "burn_captions": True,
        },
        "theme": THEME,
        "voice": {"provider": "kokoro", "voice_id": "af_heart", "speed": 0.9},
        "audio": {"sfx": True, "sfx_volume_db": -24},
        "thumbnail": {
            "template": "big_text_icon",
            "text": "LEARN NUMPY FAST",
            "icon": "icon:lucide/code",
            "background_token": "bg_1",
        },
        "scenes": scenes,
    }
    return spec


if __name__ == "__main__":
    spec = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    words = sum(len(scene["narration"].split()) for scene in spec["scenes"])
    print(f"wrote {OUT} with {len(spec['scenes'])} scenes and {words} narration words")
