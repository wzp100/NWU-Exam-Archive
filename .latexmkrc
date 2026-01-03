# .latexmkrc - ensure the project's `common/` folder is on TEXINPUTS

use Cwd qw(getcwd abs_path);

my $root = getcwd();

# Walk upwards until we find a directory containing `common/`, or hit the filesystem root.
while (!-d "$root/common" && $root ne abs_path("$root/..")) {
    $root = abs_path("$root/..");
}

if (-d "$root/common") {
    my $sep = ($^O eq 'MSWin32') ? ';' : ':';

    my $common_dir = abs_path("$root/common");
    $common_dir =~ s{\\}{/}g;
    my $common_path = "$common_dir//";

    my $existing = $ENV{'TEXINPUTS'} // '';
    $ENV{'TEXINPUTS'} = $common_path . $sep . $existing;

    print "LatexmkRC: Using TEXINPUTS += $common_path\n";
} else {
    print "LatexmkRC: Could not find 'common' directory; nwu_exam.cls may not be found.\n";
}

$pdf_mode = 1;
$pdflatex = 'xelatex -synctex=1 -interaction=nonstopmode -file-line-error %O %S';
