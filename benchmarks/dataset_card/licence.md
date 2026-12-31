[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) covers the parts below, as far as the owner of this dataset
has rights on them, and nothing else:

- the questions and their expected answers (`question` and `question_key`), also where a log or a grade repeats them;
- the grades and the notes of a person (`grades`, the `final_` columns where `final_by` is `persons`, and the folders
  `withdrawn`);
- what the program noted, measured or counted, such as the settings, the costs, the times and `removed_reasons`: all
  the columns of `runs`, and those of `answers` that the list below does not name;
- the choice and the order of all this in tables, and the page of the dataset.

It does not cover what an AI model wrote:

- the answers: the columns `screen` and `messages`, and the logs in the folder `runs`;
- the grades given by an AI model, and their words: the `provisional_` columns, the `final_` columns where `final_by` is
  `graders`, and the folders `provisional` and `graders`.

This dataset gives no other licence on these parts. The terms of Hugging Face let its users use them through its
services. The provider of a model can limit what its customers do with the answers, such as the training of another
model: read its terms before you reuse them. `model_id`, in `runs`, names the model of an answer, and
`provisional_reader` the one of a provisional grade. [`models.toml`](https://github.com/tryph0n/priceblind/blob/main/benchmarks/models.toml) gives
the address of the terms of most providers, in `terms`.

The program and the invented shops are in [their own repository](https://github.com/tryph0n/priceblind), under the MIT licence. Their texts keep
this licence where a log or an answer repeats them.

Name the source as `$author`, with a link to this dataset. Please also say, with each figure, if it comes from
provisional grades: they are not checked.
