# Contributing to Awesome Tech Jobs India

Thanks for helping people find work.

## Add a company in the browser

1. Star this repository, then open your pull request. Pull requests are merged only after the star.
2. Find the board and the id in the address of any job of the company. The [README](README.md#add-a-company) has a table for this.
3. [Open companies.json for editing](https://github.com/karthikrshet/awesome-tech-jobs-india/edit/main/companies.json) and add one line in the order of the alphabet:

   ```json
   {"name": "Acme", "board": "greenhouse", "id": "acme"},
   ```

4. Press **Commit changes**, then **Propose changes**, then **Create pull request**. Use the title `Add Acme`.
5. Wait for the check. It reads the board and tells you what it found. If it is red, open it to read what needs a fix.

## Add a company from the command line

Fork this repository on GitHub first. Then:

```bash
git clone https://github.com/YOUR-NAME/awesome-tech-jobs-india
cd awesome-tech-jobs-india
git checkout -b add-acme
# add one line to companies.json
python3 scripts/jobs.py check --new-since main
git commit -am "Add Acme"
git push -u origin add-acme
```

Open the link that `git push` prints to create the pull request.

## What gets accepted

- Companies that hire tech people in India, or remotely from anywhere.
- Jobs on the board of the company itself. No recruitment agencies that hide the name of the employer.
- Companies that do not ask applicants for money, at any step.

## What gets removed

- Companies that charge applicants, or that collect data without a real job.
- Boards that no longer exist.

If you see a fake job or a company that asks for money, [open an issue](https://github.com/karthikrshet/awesome-tech-jobs-india/issues/new) and say what happened.

## How a job gets into the list

The script [`scripts/jobs.py`](scripts/jobs.py) reads the public boards once a day. It keeps a job when the title is a tech job, the place is in India or the job is open to people anywhere, and it was posted in the last 60 days. The rules are simple word lists, so a job can land in the wrong section. Tell us when you see one, or improve the word lists and add the title to the tests:

```bash
python3 -m unittest discover -s tests
```

Do not edit the tables in README.md or jobs.json. Both are written again every day.
