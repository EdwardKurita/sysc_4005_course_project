from sysc_4005_course_project.model.random_generation import *
from sysc_4005_course_project.model.model import model
from sysc_4005_course_project.model.config import *
from sysc_4005_course_project.tests.test_orchestrator import *

import inquirer as iq

def main() -> None:
    choices = [
        'SIMULATE', 
        'TESTS', 
        'EXIT'
    ]

    questions = [
        iq.List(
            'choice',
            message="Please select an option:",
            choices=choices,
        ),
    ]

    answers = iq.prompt(questions)

    if answers:
        if answers['choice'] == 'SIMULATE':
            print("RUNNING SIMULATION")
            model()
            return main()

        elif answers['choice'] == 'TESTS':
            print("RUN TEST ORCHESTRATOR")
            test_orchestrator()
            return main()

        elif answers['choice'] == 'EXIT':
            print("CLEAN EXIT")

        else:
            print("INVALID ANSWER")
            return main()

    else:
        print("NO ANSWER GIVEN. ENDING PROGRAM.")
    